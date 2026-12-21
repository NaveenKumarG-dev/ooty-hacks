"""Tests for dataset discovery, metadata ignoring, and filename normalization."""

from pathlib import Path

from fireline.data.discovery import is_ignored_path, match_veg_fm_topo_layer


def test_ignored_macos_metadata() -> None:
    assert is_ignored_path(Path("datasets/BurnMD/__MACOSX/BurnMD/._file.shp"))
    assert is_ignored_path(Path("datasets/BurnMD/BurnMD/.DS_Store"))
    assert is_ignored_path(Path("datasets/BurnMD/BurnMD/._California"))
    assert not is_ignored_path(Path("datasets/BurnMD/BurnMD/California/2019/CA_LINES_2019.shp"))


def test_veg_fm_topo_layer_matching() -> None:
    cases = {
        "ak_asp2020.tif": "asp",
        "lf2020_asp_conus.tif": "asp",
        "ak_elev2020.tif": "elev",
        "lf2020_elev_conus.tif": "elev",
        "ak_slpd2020.tif": "slpd",
        "lf2020_slpd_conus.tif": "slpd",
        "evt.tif": "evt",
        "lf2023_evt_conus.tif": "evt",
        "fbfm13.tif": "fbfm13",
        "lf2023_fbfm13_conus.tif": "fbfm13",
        "lf2020_f13_200.tif": "fbfm13",
        "fbfm40.tif": "fbfm40",
        "lf2023_fbfm40_conus.tif": "fbfm40",
        "lf2020_f40_200.tif": "fbfm40",
        "220f13_22.tif": "fbfm13",
        "220f40_22.tif": "fbfm40",
        "ak_220f13_22.tif": "fbfm13",
        "ak_220f40_22.tif": "fbfm40",
        "240evt.tif": "evt",
        "lf2023_roads_conus.tif": "roads",
        "unknown_layer.tif": None,
    }
    for fname, expected in cases.items():
        assert match_veg_fm_topo_layer(fname) == expected, f"Failed for {fname}"
