"""Unit tests for thresholds config loading and validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from hoarfrost.domain.config import load_thresholds
from hoarfrost.domain.models import CropClass
from pydantic import ValidationError


def test_default_thresholds_config_loads_and_is_unreviewed() -> None:
    cfg = load_thresholds()
    assert cfg.reviewed is False
    assert cfg.source == "TODO"
    assert cfg.params_version
    assert cfg.crop_thresholds_c[CropClass.SENSITIVE] == 1.0
    assert cfg.crop_thresholds_c[CropClass.MODERATE] == 0.0
    assert cfg.crop_thresholds_c[CropClass.HARDY] == -2.0
    assert cfg.rad_coeff_a_c == 3.0
    assert cfg.wind_scale_b_ms == 4.0
    assert cfg.calf_trigger_c == 7.0
    assert cfg.heater_trigger_c == 10.0
    assert cfg.low_lying_adjust_c == 1.0


def test_load_thresholds_missing_file_fails_loudly(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_thresholds(tmp_path / "missing.json")


def test_load_thresholds_rejects_unbounded_low_lying_adjust(tmp_path: Path) -> None:
    cfg = load_thresholds().model_dump(mode="json")
    cfg["low_lying_adjust_c"] = 2.5
    bad_file = tmp_path / "thresholds.json"
    bad_file.write_text(json.dumps(cfg), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_thresholds(bad_file)


def test_load_thresholds_rejects_missing_crop_class(tmp_path: Path) -> None:
    cfg = load_thresholds().model_dump(mode="json")
    del cfg["crop_thresholds_c"]["hardy"]
    bad_file = tmp_path / "thresholds.json"
    bad_file.write_text(json.dumps(cfg), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_thresholds(bad_file)


def test_load_thresholds_rejects_extra_fields(tmp_path: Path) -> None:
    cfg = load_thresholds().model_dump(mode="json")
    cfg["unknown_key"] = 123
    bad_file = tmp_path / "thresholds.json"
    bad_file.write_text(json.dumps(cfg), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_thresholds(bad_file)
