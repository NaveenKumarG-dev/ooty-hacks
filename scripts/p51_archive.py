"""Optional bounded acquisition. No network code in model inference."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json, hashlib, requests
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

BASE = Path("artifacts/phase5/gfs51")
RUNS = {"2023081600": (9, 12, 15, 18), "2023033112": (6, 9, 12, 15, 18)}
FIELDS = {
    "TMP:2 m above ground",
    "RH:2 m above ground",
    "UGRD:10 m above ground",
    "VGRD:10 m above ground",
    "APCP:surface",
}


def get(key):
    cycle, h = key
    stem = f"{cycle}-{h}"
    dest = BASE / (stem + ".grib")
    meta = BASE / (stem + ".json")
    url = f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{cycle[:8]}/{cycle[8:]}/atmos/gfs.t{cycle[8:]}z.pgrb2.1p00.f{h:03d}"
    if (
        meta.exists()
        and dest.exists()
        and json.loads(meta.read_text())["sha256"] == hashlib.sha256(dest.read_bytes()).hexdigest()
    ):
        return
    session = requests.Session()
    session.mount("https://", requests.adapters.HTTPAdapter(max_retries=2))
    idx = session.get(url + ".idx", timeout=20)
    idx.raise_for_status()
    lines = idx.text.splitlines()
    data = b""
    fields = []
    times = [parsedate_to_datetime(idx.headers["Last-Modified"])]
    for i, line in enumerate(lines):
        parts = line.split(":")
        if ":".join(parts[3:5]) not in FIELDS or (
            parts[3] == "APCP" and any(":APCP:" in f for f in fields)
        ):
            continue
        assert parts[2] == "d=" + cycle
        a = int(parts[1])
        b = int(lines[i + 1].split(":")[1]) - 1
        assert 0 < b - a < 250000
        with session.get(url, headers={"Range": f"bytes={a}-{b}"}, timeout=20, stream=True) as r:
            assert r.status_code == 206 and r.headers["Content-Range"].startswith(f"bytes {a}-{b}/"), (
                r.status_code,
                r.headers,
            )
            assert (
                len(r.content) == b - a + 1
                and r.content.startswith(b"GRIB")
                and r.content.endswith(b"7777")
            )
            times.append(parsedate_to_datetime(r.headers["Last-Modified"]))
            data += r.content
        fields.append(line)
    assert len(fields) == 5, fields
    dest.write_bytes(data)
    meta.write_text(
        json.dumps(
            dict(
                url=url,
                fields=fields,
                available=max(times).isoformat(),
                bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
            ),
            indent=2,
        )
    )
    print(stem, len(data), max(times))


if __name__ == "__main__":
    BASE.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(get, [(k, h) for k, v in RUNS.items() for h in v]))
