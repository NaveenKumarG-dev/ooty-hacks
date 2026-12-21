"""Small two-level spatial predictor. All outputs are new-burn logits."""

import torch
from torch import nn
from fireline.predictive.inputs import DIRECT, CHANNELS, prior_logit


def block(a, b):
    return nn.Sequential(
        nn.Conv2d(a, b, 3, padding=1, bias=False),
        nn.GroupNorm(4, b),
        nn.SiLU(),
        nn.Conv2d(b, b, 3, padding=1, bias=False),
        nn.GroupNorm(4, b),
        nn.SiLU(),
    )


class ProgressionNet(nn.Module):
    def __init__(self, guided):
        super().__init__()
        self.guided = guided
        self.channels = len(CHANNELS if guided else DIRECT)
        self.down = block(self.channels, 12)
        self.middle = block(12, 24)
        self.bottom = block(24, 48)
        self.up = nn.Upsample(scale_factor=2, mode="nearest")
        self.pool = nn.MaxPool2d(2)
        self.decode = block(72, 24)
        self.finish = nn.Sequential(block(36, 12), nn.Conv2d(12, 1, 1))

    def forward(self, x):
        a = self.down(x[:, : self.channels])
        b = self.middle(self.pool(a))
        z = self.bottom(self.pool(b))
        h = self.decode(torch.cat([b, self.up(z)], 1))
        y = self.finish(torch.cat([a, self.up(h)], 1))[:, 0].float()
        return y + prior_logit(x) if self.guided else y
