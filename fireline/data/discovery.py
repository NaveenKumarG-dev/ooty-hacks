"""Dataset discovery and filename normalization for PyroStack and BurnMD."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from fireline.core.constants import IGNORED_FS_NAMES

# Expected PyroStack layers grouped by subdirectory
PYROSTACK_SUBDIRS: dict[str, tuple[str, ...]] = {
    "fire_spread": ("farea", "fline", "nfp", "frp"),
    "low_res_climate": ("d2m", "sp", "t2m", "tp"),
    "high_res_climate": ("lh", "lw", "m1", "m10", "m100", "wd", "ws"),
    "fuel_structure": ("cbd", "cbh", "cc", "ch"),
    "veg_fm_topo": ("asp", "elev", "slpd", "evt", "fbfm13", "fbfm40", "roads"),
}

ALL_PYROSTACK_LAYERS: tuple[str, ...] = tuple(
    layer for layers in PYROSTACK_SUBDIRS.values() for layer in layers
)

# Regex patterns to normalize variable veg_fm_topo filenames across CONUS/AK and years
VEG_FM_TOPO_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("asp", re.compile(r"asp", re.IGNORECASE)),
    ("elev", re.compile(r"elev", re.IGNORECASE)),
    ("slpd", re.compile(r"slp[d]?", re.IGNORECASE)),
    ("evt", re.compile(r"evt", re.IGNORECASE)),
    ("fbfm13", re.compile(r"(fbfm13|fm13|\bf13\b|_f13_)", re.IGNORECASE)),
    ("fbfm40", re.compile(r"(fbfm40|fm40|\bf40\b|_f40_)", re.IGNORECASE)),
    ("roads", re.compile(r"roads?", re.IGNORECASE)),
)


def is_ignored_path(path: Path, extra_ignore: set[str] | None = None) -> bool:
    """Return True if any path component is OS/extraction metadata."""
    ignore = IGNORED_FS_NAMES if extra_ignore is None else (IGNORED_FS_NAMES | extra_ignore)
    return any(part in ignore or part.startswith("._") for part in path.parts)


def match_veg_fm_topo_layer(filename: str) -> str | None:
    """Map a variable LANDFIRE filename in veg_fm_topo/ to a canonical layer key."""
    stem = Path(filename).stem.lower()
    # Direct exact/substring checks for fbfm13/fbfm40/f13/f40 carefully ordered
    if "fbfm13" in stem or "fm13" in stem or re.search(r"(^|_|\d)f13(_|$|\d)", stem):
        return "fbfm13"
    if "fbfm40" in stem or "fm40" in stem or re.search(r"(^|_|\d)f40(_|$|\d)", stem):
        return "fbfm40"
    for layer_key, pattern in VEG_FM_TOPO_PATTERNS:
        if layer_key in ("fbfm13", "fbfm40"):
            continue
        if pattern.search(stem):
            return layer_key
    return None


def resolve_pyrostack_layers(incident_dir: Path) -> dict[str, Path]:
    """Discover canonical layer name -> relative/absolute TIF Path for one PyroStack incident."""
    found: dict[str, Path] = {}
    for subdir, expected_layers in PYROSTACK_SUBDIRS.items():
        sub_path = incident_dir / subdir
        if not sub_path.is_dir():
            continue
        for tif in sorted(sub_path.iterdir()):
            if not tif.is_file() or tif.suffix.lower() not in {".tif", ".tiff"}:
                continue
            if is_ignored_path(tif):
                continue
            if subdir == "veg_fm_topo":
                key = match_veg_fm_topo_layer(tif.name)
                if key is not None and key not in found:
                    found[key] = tif
            else:
                stem = tif.stem.lower()
                if stem in expected_layers:
                    found[stem] = tif
    return found


@dataclass(slots=True)
class PyroStackIncidentRef:
    event_id: str
    year: int
    state: str
    rel_dir: str
    abs_dir: Path
    has_fire_times: bool
    layers: dict[str, Path] = field(default_factory=dict)
    unmatched_files: list[str] = field(default_factory=list)


def discover_pyrostack_incidents(pyrostack_dir: Path, repo_root: Path) -> list[PyroStackIncidentRef]:
    """Enumerate all locally available PyroStack wildfire incident directories."""
    incidents: list[PyroStackIncidentRef] = []
    if not pyrostack_dir.is_dir():
        raise FileNotFoundError(f"PyroStack directory not found: {pyrostack_dir}")

    for year_dir in sorted(pyrostack_dir.iterdir()):
        if not year_dir.is_dir() or not year_dir.name.startswith("fires_"):
            continue
        try:
            year = int(year_dir.name.split("_", 1)[1])
        except (IndexError, ValueError):
            continue
        cubes_dir = year_dir / "cubes"
        if not cubes_dir.is_dir():
            continue
        for inc_dir in sorted(cubes_dir.iterdir()):
            if not inc_dir.is_dir() or is_ignored_path(inc_dir):
                continue
            event_id = inc_dir.name
            state = event_id[:2].upper() if len(event_id) >= 2 and event_id[:2].isalpha() else "UNK"
            layers = resolve_pyrostack_layers(inc_dir)
            matched_paths = set(layers.values())
            unmatched: list[str] = []
            for subdir in PYROSTACK_SUBDIRS:
                sp = inc_dir / subdir
                if not sp.is_dir():
                    continue
                for f in sorted(sp.iterdir()):
                    if f.is_file() and f not in matched_paths and not is_ignored_path(f):
                        unmatched.append(str(f.relative_to(inc_dir).as_posix()))

            rel_dir = inc_dir.resolve().relative_to(repo_root.resolve()).as_posix()
            incidents.append(
                PyroStackIncidentRef(
                    event_id=event_id,
                    year=year,
                    state=state,
                    rel_dir=rel_dir,
                    abs_dir=inc_dir.resolve(),
                    has_fire_times=(inc_dir / "fire_times.csv").is_file(),
                    layers=layers,
                    unmatched_files=unmatched,
                )
            )
    return incidents


@dataclass(slots=True)
class BurnMDShapefileRef:
    state: str
    year: int
    scope: str  # "state_summary" or "incident"
    fire_name: str | None
    layer_kind: str  # "lines", "points", "polygons", "other"
    rel_path: str
    abs_path: Path
    has_dbf: bool
    has_shx: bool
    has_cpg: bool
    has_prj: bool


def _classify_burnmd_layer_kind(filename: str) -> str:
    upper = filename.upper()
    if "LINE" in upper:
        return "lines"
    if "POINT" in upper:
        return "points"
    if "POLY" in upper:
        return "polygons"
    return "other"


def discover_burnmd_shapefiles(burnmd_dir: Path, repo_root: Path) -> list[BurnMDShapefileRef]:
    """Enumerate all BurnMD shapefiles while ignoring macOS metadata."""
    if not burnmd_dir.is_dir():
        raise FileNotFoundError(f"BurnMD directory not found: {burnmd_dir}")

    refs: list[BurnMDShapefileRef] = []
    for state_dir in sorted(burnmd_dir.iterdir()):
        if not state_dir.is_dir() or is_ignored_path(state_dir):
            continue
        state = state_dir.name
        for year_dir in sorted(state_dir.iterdir()):
            if not year_dir.is_dir() or is_ignored_path(year_dir):
                continue
            try:
                year = int(year_dir.name)
            except ValueError:
                continue

            # State-level shapefiles directly in <State>/<Year>/
            for shp in sorted(year_dir.glob("*.shp")):
                if is_ignored_path(shp):
                    continue
                base = shp.with_suffix("")
                refs.append(
                    BurnMDShapefileRef(
                        state=state,
                        year=year,
                        scope="state_summary",
                        fire_name=None,
                        layer_kind=_classify_burnmd_layer_kind(shp.name),
                        rel_path=shp.resolve().relative_to(repo_root.resolve()).as_posix(),
                        abs_path=shp.resolve(),
                        has_dbf=base.with_suffix(".dbf").is_file(),
                        has_shx=base.with_suffix(".shx").is_file(),
                        has_cpg=base.with_suffix(".cpg").is_file(),
                        has_prj=base.with_suffix(".prj").is_file(),
                    )
                )

            # Incident-level shapefiles under <State>/<Year>/fires/<FireName>/
            fires_dir = year_dir / "fires"
            if fires_dir.is_dir():
                for fire_dir in sorted(fires_dir.iterdir()):
                    if not fire_dir.is_dir() or is_ignored_path(fire_dir):
                        continue
                    for shp in sorted(fire_dir.glob("*.shp")):
                        if is_ignored_path(shp):
                            continue
                        base = shp.with_suffix("")
                        refs.append(
                            BurnMDShapefileRef(
                                state=state,
                                year=year,
                                scope="incident",
                                fire_name=fire_dir.name,
                                layer_kind=_classify_burnmd_layer_kind(shp.name),
                                rel_path=shp.resolve().relative_to(repo_root.resolve()).as_posix(),
                                abs_path=shp.resolve(),
                                has_dbf=base.with_suffix(".dbf").is_file(),
                                has_shx=base.with_suffix(".shx").is_file(),
                                has_cpg=base.with_suffix(".cpg").is_file(),
                                has_prj=base.with_suffix(".prj").is_file(),
                            )
                        )
    return refs
