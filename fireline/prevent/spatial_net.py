"""Lightweight, padding-safe spatial neural architectures for Phase 6.1 PREVENT.

Designed for:
- Arbitrary raster sizes (native 300 m variable cubes AND canonical 64 x 64 @ 100 m grids).
- Zero cube-boundary zero-padding leakage (replicate padding + masked valid-only loss).
- Fast training on RTX 4050 (~6 GB VRAM) and fast CPU-only offline inference.
"""

from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F


class _ResDilatedBlock(nn.Module):
    def __init__(self, channels: int, dilation: int, dropout: float = 0.15) -> None:
        super().__init__()
        self.pad = dilation
        self.conv1 = nn.Conv2d(channels, channels, kernel_size=3, dilation=dilation, padding=0, bias=False)
        self.gn1 = nn.GroupNorm(num_groups=8, num_channels=channels)
        self.conv2 = nn.Conv2d(channels, channels, kernel_size=3, dilation=1, padding=0, bias=False)
        self.gn2 = nn.GroupNorm(num_groups=8, num_channels=channels)
        self.drop = nn.Dropout2d(dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = F.pad(x, (self.pad, self.pad, self.pad, self.pad), mode="replicate")
        h = F.silu(self.gn1(self.conv1(h)))
        h = self.drop(h)
        h = F.pad(h, (1, 1, 1, 1), mode="replicate")
        h = self.gn2(self.conv2(h))
        return F.silu(x + h)


class PreventDilatedNet(nn.Module):
    """Translation-equivariant multi-scale dilated residual ConvNet (~65k params)."""

    def __init__(self, in_channels: int, hidden: int = 32, dropout: float = 0.15) -> None:
        super().__init__()
        self.stem = nn.Sequential(
            nn.Conv2d(in_channels, hidden, kernel_size=1, bias=False),
            nn.GroupNorm(8, hidden),
            nn.SiLU(),
        )
        self.b1 = _ResDilatedBlock(hidden, dilation=1, dropout=dropout)
        self.b2 = _ResDilatedBlock(hidden, dilation=2, dropout=dropout)
        self.b3 = _ResDilatedBlock(hidden, dilation=4, dropout=dropout)
        self.head = nn.Sequential(
            nn.Conv2d(hidden, hidden // 2, kernel_size=1),
            nn.SiLU(),
            nn.Conv2d(hidden // 2, 1, kernel_size=1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.stem(x)
        h = self.b1(h)
        h = self.b2(h)
        h = self.b3(h)
        return self.head(h).squeeze(1)


class _ConvBlock(nn.Module):
    def __init__(self, c_in: int, c_out: int, dropout: float = 0.1) -> None:
        super().__init__()
        g = 8 if c_out % 8 == 0 else 4
        self.conv1 = nn.Conv2d(c_in, c_out, 3, padding=0, bias=False)
        self.gn1 = nn.GroupNorm(g, c_out)
        self.conv2 = nn.Conv2d(c_out, c_out, 3, padding=0, bias=False)
        self.gn2 = nn.GroupNorm(g, c_out)
        self.drop = nn.Dropout2d(dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = F.pad(x, (1, 1, 1, 1), mode="replicate")
        h = F.silu(self.gn1(self.conv1(h)))
        h = self.drop(h)
        h = F.pad(h, (1, 1, 1, 1), mode="replicate")
        h = F.silu(self.gn2(self.conv2(h)))
        return h


class PreventUNet(nn.Module):
    """Compact 2-level U-Net with replicate padding (~135k params) for arbitrary H, W."""

    def __init__(self, in_channels: int, base: int = 24, dropout: float = 0.15) -> None:
        super().__init__()
        self.enc1 = _ConvBlock(in_channels, base, dropout=dropout)
        self.enc2 = _ConvBlock(base, base * 2, dropout=dropout)
        self.bot = _ConvBlock(base * 2, base * 4, dropout=dropout)
        self.dec2 = _ConvBlock(base * 4 + base * 2, base * 2, dropout=dropout)
        self.dec1 = _ConvBlock(base * 2 + base, base, dropout=dropout)
        self.head = nn.Conv2d(base, 1, kernel_size=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        _, _, h0, w0 = x.shape
        pad_h = (4 - h0 % 4) % 4
        pad_w = (4 - w0 % 4) % 4
        if pad_h or pad_w:
            x = F.pad(x, (0, pad_w, 0, pad_h), mode="replicate")
        e1 = self.enc1(x)
        e2 = self.enc2(F.max_pool2d(e1, 2))
        b = self.bot(F.max_pool2d(e2, 2))
        d2 = F.interpolate(b, size=e2.shape[-2:], mode="bilinear", align_corners=False)
        d2 = self.dec2(torch.cat([d2, e2], dim=1))
        d1 = F.interpolate(d2, size=e1.shape[-2:], mode="bilinear", align_corners=False)
        d1 = self.dec1(torch.cat([d1, e1], dim=1))
        out = self.head(d1).squeeze(1)
        return out[:, :h0, :w0]
