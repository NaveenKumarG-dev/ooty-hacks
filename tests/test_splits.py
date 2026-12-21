"""Tests for spatial alignment, CRS handling, and leakage-safe partitioning."""

import pandas as pd
import pytest

from fireline.data.splits import build_splits, verify_no_leakage


def _synthetic_inventory() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"event_id": "CA2019A", "year": 2019, "state": "CA", "region": "CONUS", "has_fire_times": True, "n_corrupt_files": 0, "n_feds_steps": 5, "temporal_aligned": True, "farea_burned_px_final": 40, "duration_hours": 60.0},
            {"event_id": "AZ2019B", "year": 2019, "state": "AZ", "region": "CONUS", "has_fire_times": True, "n_corrupt_files": 0, "n_feds_steps": 4, "temporal_aligned": True, "farea_burned_px_final": 25, "duration_hours": 48.0},
            {"event_id": "OR2023C", "year": 2023, "state": "OR", "region": "CONUS", "has_fire_times": True, "n_corrupt_files": 0, "n_feds_steps": 6, "temporal_aligned": True, "farea_burned_px_final": 60, "duration_hours": 72.0},
            {"event_id": "NV2024D", "year": 2024, "state": "NV", "region": "CONUS", "has_fire_times": True, "n_corrupt_files": 0, "n_feds_steps": 7, "temporal_aligned": True, "farea_burned_px_final": 100, "duration_hours": 84.0},
            {"event_id": "AK2024E", "year": 2024, "state": "AK", "region": "AK", "has_fire_times": True, "n_corrupt_files": 0, "n_feds_steps": 1, "temporal_aligned": True, "farea_burned_px_final": 5, "duration_hours": 12.0},
        ]
    )


def test_chronological_and_geographic_splits_disjoint() -> None:
    inv = _synthetic_inventory()
    bm_audit = {"pyrostack_2019_overlap_matches": [{"pyrostack_event_id": "CA2019A"}]}
    split_df, summary = build_splits(inv, burnmd_audit=bm_audit)

    assert summary["chronological_split"]["disjoint_incidents"] is True
    assert summary["geographic_split"]["disjoint_incidents"] is True
    assert summary["chronological_split"]["train_count"] == 2
    assert summary["chronological_split"]["val_count"] == 1
    assert summary["chronological_split"]["test_count"] == 1
    assert summary["chronological_split"]["excluded_count"] == 1
    assert summary["chronological_split"]["burnmd_overlap_in_val_or_test"] == 0
    assert bool(split_df.loc[split_df["event_id"] == "CA2019A", "overlaps_burnmd_2019"].iloc[0])


def test_verify_no_leakage_catches_overlap() -> None:
    bad = pd.DataFrame(
        [
            {"event_id": "INC1", "split": "train"},
            {"event_id": "INC1", "split": "test"},
        ]
    )
    with pytest.raises(ValueError, match="Data leakage detected"):
        verify_no_leakage(bad, "split")
