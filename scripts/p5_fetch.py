"""Optional repeat acquisition. Pin both byte ranges, append only verified 206 responses."""

from pathlib import Path
import json, hashlib, shutil
from urllib.request import urlopen, Request

D = Path("artifacts/phase5")
OUT = Path("reports/phase_5")


def fetch(url, dest, digest, start=None, length=None):
    if not dest.exists():
        part = dest.with_suffix(dest.suffix + ".part")
        pos = part.stat().st_size if part.exists() else 0
        if start is None:
            with urlopen(url, timeout=120) as response, part.open("wb") as f:
                shutil.copyfileobj(response, f)
        elif pos < length:
            first, last = start + pos, start + length - 1
            req = Request(url, headers={"Range": f"bytes={first}-{last}"})
            with urlopen(req, timeout=120) as response:
                if (
                    response.status != 206
                    or response.headers.get("Content-Range") != f"bytes {first}-{last}/1164380710"
                ):
                    raise ValueError("Archive changed")
                with part.open("ab") as f:
                    shutil.copyfileobj(response, f)
        if hashlib.sha256(part.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Source drift: {part}")
        part.rename(dest)
    if hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Source drift: {dest}")


if __name__ == "__main__":
    D.mkdir(exist_ok=True, parents=True)
    p = json.loads((OUT / "prefix.json").read_text())
    info = json.loads((OUT / "expansion.json").read_text())
    fetch(info["url"], D / "2014.prefix", p["sha256"], 0, p["size"])
    fetch(info["url"].split("?")[0], D / "tail.bin", info["index_sha256"], 1163000000, 1380710)
    a = json.loads((OUT / "odf_sources.json").read_text())
    for name, url in a["urls"].items():
        fetch(url, D / (name + ".csv"), a["sha256"][name])
