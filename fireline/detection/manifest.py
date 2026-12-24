"""Manifest loading, artifact resolution, and SHA-256 integrity verification."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_MANIFEST_ID = "pyro_guard_react_stage1_v1_1"
MANIFEST_DIR = Path(__file__).resolve().parent / "manifests"


def sha256_file(path: Path | str) -> str:
    """Compute lowercase hexadecimal SHA-256 digest of a file."""
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass(frozen=True)
class DetectionManifest:
    manifest_id: str
    raw: dict[str, Any]

    @property
    def checkpoint_filename(self) -> str:
        return str(self.raw["artifacts"]["checkpoint_filename"])

    @property
    def checkpoint_sha256(self) -> str:
        return str(self.raw["artifacts"]["checkpoint_sha256"]).lower()

    @property
    def norm_stats_filename(self) -> str:
        return str(self.raw["artifacts"]["norm_stats_filename"])

    @property
    def norm_stats_sha256(self) -> str:
        return str(self.raw["artifacts"]["norm_stats_sha256"]).lower()

    @property
    def local_storage_dir(self) -> str:
        return str(self.raw["artifacts"]["local_storage_dir"])

    @property
    def architecture(self) -> dict[str, Any]:
        return dict(self.raw["architecture"])

    @property
    def input_spec(self) -> dict[str, Any]:
        return dict(self.raw["input_spec"])

    @property
    def postprocessing(self) -> dict[str, Any]:
        return dict(self.raw["postprocessing"])

    @property
    def model_name(self) -> str:
        return str(self.raw["model_name"])

    @property
    def experiment_name(self) -> str:
        return str(self.raw["experiment_name"])


def load_manifest(manifest_id: str = DEFAULT_MANIFEST_ID) -> DetectionManifest:
    path = MANIFEST_DIR / f"{manifest_id}.json"
    if not path.is_file():
        raise FileNotFoundError(f"Detection manifest not found: {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    return DetectionManifest(manifest_id=manifest_id, raw=raw)


def resolve_verified_artifacts(
    repo_root: Path | None = None,
    manifest_id: str = DEFAULT_MANIFEST_ID,
    artifact_dir: Path | str | None = None,
) -> tuple[DetectionManifest, Path, Path, dict[str, Any]]:
    """Locate and SHA-256-verify frozen detection checkpoint and norm stats before loading."""
    manifest = load_manifest(manifest_id)
    root = (repo_root or Path(__file__).resolve().parents[2]).resolve()
    env_override = os.getenv("FIRELINE_DETECTION_DIR")
    base_dir = Path(artifact_dir) if artifact_dir else (Path(env_override) if env_override else root / manifest.local_storage_dir)

    ckpt_path = base_dir / manifest.checkpoint_filename
    norm_path = base_dir / manifest.norm_stats_filename
    if not ckpt_path.is_file():
        raise FileNotFoundError(
            f"Detection checkpoint missing at {ckpt_path}. Copy unmodified artifact from "
            f"{manifest.raw['provenance']['source_repository']}\\{manifest.raw['artifacts']['checkpoint_source_relpath']}."
        )
    if not norm_path.is_file():
        raise FileNotFoundError(f"Detection norm stats missing at {norm_path}.")

    actual_ckpt_sha = sha256_file(ckpt_path)
    if actual_ckpt_sha != manifest.checkpoint_sha256:
        raise ValueError(
            f"Detection checkpoint SHA-256 mismatch: expected {manifest.checkpoint_sha256}, got {actual_ckpt_sha}."
        )
    actual_norm_sha = sha256_file(norm_path)
    if actual_norm_sha != manifest.norm_stats_sha256:
        raise ValueError(
            f"Detection norm_stats SHA-256 mismatch: expected {manifest.norm_stats_sha256}, got {actual_norm_sha}."
        )
    norm_stats = json.loads(norm_path.read_text(encoding="utf-8"))
    return manifest, ckpt_path, norm_path, norm_stats
