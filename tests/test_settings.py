from pathlib import Path

import pytest

from docscan.settings import (
    EraseRect,
    PageSettings,
    SettingsError,
    load_config,
    natural_key,
    parse_erase_specs,
    parse_rotate_specs,
    settings_for,
)


def test_natural_sort_orders_numbers_numerically():
    names = [Path("IMG_10.jpg"), Path("IMG_2.jpg"), Path("IMG_1.jpg")]
    assert [p.name for p in sorted(names, key=natural_key)] == [
        "IMG_1.jpg",
        "IMG_2.jpg",
        "IMG_10.jpg",
    ]


def test_config_merges_defaults_and_page_override(tmp_path):
    config = tmp_path / "config.json"
    config.write_text(
        """
        {
          "defaults": {"mode": "auto", "border": [0.05, 0.13, 0.05, 0.04]},
          "pages": {
            "page-02.jpg": {
              "rotate": 90,
              "border": [0.05, 0.08, 0.05, 0.04]
            }
          }
        }
        """,
        encoding="utf-8",
    )
    defaults, pages = load_config(config)
    assert defaults.mode == "auto"
    assert defaults.border[1] == pytest.approx(0.13)

    settings = settings_for(Path("page-02.jpg"), defaults, pages)
    assert settings.rotate == 90
    assert settings.border[1] == pytest.approx(0.08)

    unaffected = settings_for(Path("page-01.jpg"), defaults, pages)
    assert unaffected.rotate == 0
    assert unaffected.border[1] == pytest.approx(0.13)


def test_stem_can_match_page_override(tmp_path):
    config = tmp_path / "config.json"
    config.write_text(
        '{"pages": {"page-02": {"rotate": 90}}}',
        encoding="utf-8",
    )
    defaults, pages = load_config(config)
    assert settings_for(Path("page-02.jpg"), defaults, pages).rotate == 90


def test_invalid_mode_is_rejected():
    with pytest.raises(SettingsError):
        PageSettings(mode="sepia")


def test_invalid_rotation_is_rejected():
    with pytest.raises(SettingsError):
        PageSettings(rotate=45)


def test_erase_rect_requires_page_bounds():
    with pytest.raises(SettingsError):
        EraseRect(0.9, 0.0, 0.2, 0.1)


def test_cli_specs_parse():
    rotations = parse_rotate_specs(["page-02.jpg=90", "page-03=180"])
    assert rotations["page-02.jpg"]["rotate"] == 90
    assert rotations["page-03"]["rotate"] == 180

    erase = parse_erase_specs(["page-01.jpg=0,0,0.2,0.08"])
    assert erase["page-01.jpg"]["erase"][0][2] == pytest.approx(0.2)

    settings = PageSettings().merged(erase["page-01.jpg"])
    assert settings.erase[0].w == pytest.approx(0.2)
