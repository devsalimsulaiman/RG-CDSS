"""
test_tier_config.py
-------------------
Tests for the P&T tier configuration (tiers_config.json) that supplies G_rank in Eq. (3).
"""

import json
import os
import tempfile

from rgcdss import tiers as tier_config
from rgcdss.algorithms import run_algorithm_2
from rgcdss.scenarios import build_base_dlkg, get_scenario_registry

EXPECTED_DEFAULT_TIERS = {
    "PW_NE": 1.0, "PW_VASO": 1.0, "PW_EPI": 0.6, "PW_DOPA": 0.3, "PW_PIPTAZO": 1.0, "PW_CEFEPIME": 1.0,
    "PW_AMOXCLAV": 0.6, "PW_MEROPENEM": 1.0, "PW_GENTAMICIN": 0.6, "PW_CAZ_AVI": 1.0, "PW_LEVOFLOX": 0.6,
    "PW_AZTREONAM": 1.0,
}


def _write(obj):
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)
    return path


def test_shipped_file_matches_documented_default_tiers():
    cfg = tier_config.load_tier_config(tier_config.DEFAULT_PATH)
    assert cfg["tiers"] == EXPECTED_DEFAULT_TIERS
    assert "PLACEHOLDER" in cfg["status"]


def test_default_dlkg_uses_shipped_tiers():
    d = build_base_dlkg()
    assert {k: p.guideline_rank_g for k, p in d.pathways.items()} == EXPECTED_DEFAULT_TIERS


def test_override_changes_ranking_only_through_tier(monkeypatch):
    path = _write({"tiers": {**EXPECTED_DEFAULT_TIERS, "PW_VASO": 0.2, "PW_EPI": 0.9}})
    try:
        monkeypatch.setattr(os, "environ", {**os.environ, tier_config.ENV_VAR: path})
        item = get_scenario_registry()["Scenario A"]
        out = run_algorithm_2(item["patient"], item["primary_id"], item["dlkg"], ranking_mode="lexicographic")
        assert out.ranked_candidates[0].pathway.drug_name == "Epinephrine"
    finally:
        os.remove(path)


def test_invalid_values_and_unknown_ids_are_rejected():
    for bad in (
        {"tiers": {"PW_NE": 1.5}},
        {"tiers": {"PW_NE": "high"}},
        {"tiers": {"PW_NE": float("nan")}},
        {"tiers": {}},
        {"nothing": 1},
    ):
        path = _write(bad) if "nan" not in json.dumps(bad).lower() else None
        if path is None:  # json.dump writes NaN as a bare token, which json.load accepts
            fd, path = tempfile.mkstemp(suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write('{"tiers": {"PW_NE": NaN}}')
        try:
            try:
                tier_config.load_tier_config(path)
                raised = False
            except ValueError:
                raised = True
            assert raised, bad
        finally:
            os.remove(path)
    path = _write({"tiers": {"PW_DOES_NOT_EXIST": 0.5}})
    try:
        try:
            tier_config.apply_tier_config(build_base_dlkg(), path)
            raised = False
        except ValueError:
            raised = True
        assert raised
    finally:
        os.remove(path)
