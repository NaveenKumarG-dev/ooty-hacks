"""SegFormer model wrapper adapted for 6-band Sentinel-2 active wildfire segmentation.

Extracted from `D:\\Pyro Gaurd\\src\\fireline_react_stage1\\models.py` (author:
NaveenKumarG-dev, 2026-12-18). Parameter names and forward math are preserved
verbatim so the frozen `v1_1_exp02_skipv2_smallobj_hn` checkpoint loads with
`strict=True` and matches the original model numerically.
"""

from __future__ import annotations

import re
from typing import Mapping

import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers import SegformerConfig, SegformerForSemanticSegmentation


def remap_segformer_state_dict_keys(
    state_dict: Mapping[str, torch.Tensor],
    target_keys: set[str],
) -> dict[str, torch.Tensor]:
    """Deterministically bridge transformers 5.27 (`stages.*`) <-> 5.5 (`encoder.*`) SegFormer keys.

    Zero weights are altered — only tensor dictionary key names are translated when the
    installed `transformers` version uses the alternate SegFormer module layout.
    """
    src_keys = set(state_dict.keys())
    if src_keys == target_keys:
        return dict(state_dict)

    def _to_encoder_layout(k: str) -> str:
        k = re.sub(
            r"^model\.segformer\.stages\.(\d+)\.patch_embeddings\.",
            r"model.segformer.encoder.patch_embeddings.\1.",
            k,
        )
        k = re.sub(
            r"^model\.segformer\.stages\.(\d+)\.layer_norm\.",
            r"model.segformer.encoder.layer_norm.\1.",
            k,
        )
        k = re.sub(
            r"^model\.segformer\.stages\.(\d+)\.blocks\.(\d+)\.",
            r"model.segformer.encoder.block.\1.\2.",
            k,
        )
        k = k.replace(".layernorm_before.", ".layer_norm_1.")
        k = k.replace(".layernorm_after.", ".layer_norm_2.")
        k = k.replace(".attention.q_proj.", ".attention.self.query.")
        k = k.replace(".attention.k_proj.", ".attention.self.key.")
        k = k.replace(".attention.v_proj.", ".attention.self.value.")
        k = k.replace(".attention.o_proj.", ".attention.output.dense.")
        k = k.replace(".attention.sequence_reduction.sequence_reduction.", ".attention.self.sr.")
        k = k.replace(".attention.sequence_reduction.layer_norm.", ".attention.self.layer_norm.")
        k = k.replace(".mlp.fc1.", ".mlp.dense1.")
        k = k.replace(".mlp.fc2.", ".mlp.dense2.")
        k = re.sub(
            r"^model\.decode_head\.linear_projections\.(\d+)\.proj\.",
            r"model.decode_head.linear_c.\1.proj.",
            k,
        )
        return k

    remapped = {_to_encoder_layout(k): v for k, v in state_dict.items()}
    if set(remapped.keys()) == target_keys:
        return remapped

    raise RuntimeError(
        f"SegFormer state_dict key mismatch after deterministic remap: "
        f"missing={sorted(target_keys - set(remapped.keys()))[:5]}, "
        f"unexpected={sorted(set(remapped.keys()) - target_keys)[:5]}"
    )


class SegFormerWildfire(nn.Module):
    """SegFormer-B0 with multispectral stem adaptation and high-res residual skip heads."""

    def __init__(
        self,
        backbone_name: str = "nvidia/mit-b0",
        in_channels: int = 6,
        pretrained: bool = False,
        adapt_pretrained_stem: bool = True,
        dropout: float = 0.1,
        highres_skip: bool = False,
        highres_skip_v2: bool = False,
        local_backbone_config: dict | None = None,
    ) -> None:
        super().__init__()
        self.backbone_name = backbone_name
        self.in_channels = in_channels
        self.highres_skip = highres_skip
        self.highres_skip_v2 = highres_skip_v2

        if pretrained:
            model = SegformerForSemanticSegmentation.from_pretrained(
                backbone_name,
                num_labels=1,
                ignore_mismatched_sizes=True,
                classifier_dropout_prob=dropout,
            )
            if in_channels != 3:
                if hasattr(model.segformer, "stages"):
                    old_proj: nn.Conv2d = model.segformer.stages[0].patch_embeddings.proj
                else:
                    old_proj = model.segformer.encoder.patch_embeddings[0].proj
                new_proj = nn.Conv2d(
                    in_channels=in_channels,
                    out_channels=old_proj.out_channels,
                    kernel_size=old_proj.kernel_size,
                    stride=old_proj.stride,
                    padding=old_proj.padding,
                    bias=old_proj.bias is not None,
                )
                with torch.no_grad():
                    if adapt_pretrained_stem:
                        w = old_proj.weight.data
                        scale = 3.0 / float(in_channels)
                        if in_channels >= 3:
                            new_proj.weight.data[:, :3] = w * scale
                            mean_w = w.mean(dim=1, keepdim=True) * scale
                            for c in range(3, in_channels):
                                new_proj.weight.data[:, c : c + 1] = mean_w
                        else:
                            new_proj.weight.data.copy_(w[:, :in_channels] * scale)
                        if old_proj.bias is not None:
                            new_proj.bias.data.copy_(old_proj.bias.data)
                    else:
                        nn.init.kaiming_normal_(new_proj.weight, mode="fan_out", nonlinearity="relu")
                        if new_proj.bias is not None:
                            new_proj.bias.data.zero_()
                if hasattr(model.segformer, "stages"):
                    model.segformer.stages[0].patch_embeddings.proj = new_proj
                else:
                    model.segformer.encoder.patch_embeddings[0].proj = new_proj
                model.config.num_channels = in_channels
        else:
            # Prefer offline local config dict so inference never requires HuggingFace network access.
            if local_backbone_config is not None:
                cfg_dict = dict(local_backbone_config)
                cfg_dict["num_labels"] = 1
                cfg_dict["num_channels"] = in_channels
                cfg_dict["classifier_dropout_prob"] = dropout
                config = SegformerConfig(**cfg_dict)
            else:
                config = SegformerConfig.from_pretrained(backbone_name, num_labels=1)
                config.num_channels = in_channels
                config.classifier_dropout_prob = dropout
            model = SegformerForSemanticSegmentation(config)

        self.model = model
        if self.highres_skip:
            self.skip_head = nn.Sequential(
                nn.Conv2d(in_channels, 16, kernel_size=3, padding=1, bias=False),
                nn.BatchNorm2d(16),
                nn.GELU(),
                nn.Conv2d(16, 16, kernel_size=3, padding=1, bias=False),
                nn.BatchNorm2d(16),
                nn.GELU(),
                nn.Conv2d(16, 1, kernel_size=1),
            )
            nn.init.zeros_(self.skip_head[-1].weight)
            nn.init.zeros_(self.skip_head[-1].bias)
        if self.highres_skip_v2:
            skip_in = in_channels + (3 if in_channels >= 6 else 0)
            self.skip_v2_1x1 = nn.Sequential(
                nn.Conv2d(skip_in, 16, kernel_size=1, bias=False),
                nn.BatchNorm2d(16),
                nn.GELU(),
            )
            self.skip_v2_3x3 = nn.Sequential(
                nn.Conv2d(skip_in, 16, kernel_size=3, padding=1, bias=False),
                nn.BatchNorm2d(16),
                nn.GELU(),
            )
            self.skip_v2_fuse = nn.Sequential(
                nn.Conv2d(32, 16, kernel_size=1, bias=False),
                nn.BatchNorm2d(16),
                nn.GELU(),
                nn.Conv2d(16, 1, kernel_size=1),
            )
            nn.init.zeros_(self.skip_v2_fuse[-1].weight)
            nn.init.zeros_(self.skip_v2_fuse[-1].bias)

    def _build_skip_v2_features(self, x: torch.Tensor) -> torch.Tensor:
        if x.shape[1] < 6:
            return x
        swir1 = x[:, 4:5]
        swir2 = x[:, 5:6]
        nir = x[:, 3:4]
        swir_diff = swir2 - swir1
        swir_nir_diff = swir2 - nir
        local_bg = F.avg_pool2d(swir2, kernel_size=5, stride=1, padding=2)
        local_spike = swir2 - local_bg
        return torch.cat([x, swir_diff, swir_nir_diff, local_spike], dim=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Forward pass returning upsampled logits of shape (B, H, W)."""
        out = self.model(pixel_values=x)
        logits = out.logits
        if logits.shape[-2:] != x.shape[-2:]:
            logits = F.interpolate(logits, size=x.shape[-2:], mode="bilinear", align_corners=False)
        if self.highres_skip:
            logits = logits + self.skip_head(x)
        if self.highres_skip_v2:
            feat = self._build_skip_v2_features(x)
            h1 = self.skip_v2_1x1(feat)
            h3 = self.skip_v2_3x3(feat)
            logits = logits + self.skip_v2_fuse(torch.cat([h1, h3], dim=1))
        return logits.squeeze(1)
