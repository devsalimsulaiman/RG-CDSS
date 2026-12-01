"""
rgcdss/tiers.py
---------------
Loads the P&T contingency-tier values (G_rank in Eq. 3) from `tiers_config.json`, so that they can be
reviewed and changed WITHOUT editing source code.

The shipped values are the authors' illustrative PLACEHOLDERS: they are not derived from the Surviving
Sepsis Campaign guideline or any other source, and they are not clinical recommendations. A local
pharmacy-and-therapeutics / antimicrobial-stewardship committee must set them before any real use.

Override the file with the environment variable RGCDSS_TIER_CONFIG (path to an alternative JSON file).
If the file is absent the built-in defaults defined in rgcdss/scenarios.py are used.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Dict, Optional, Tuple

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "tiers_config.json"
ENV_VAR = "RGCDSS_TIER_CONFIG"

_CACHE: Dict[str, Tuple[float, Dict[str, object]]] = {}


def config_path(path: Optional[os.PathLike] = None) -> Path:
    if path is not None:
        return Path(path)
    env = os.environ.get(ENV_VAR)
    return Path(env) if env else DEFAULT_PATH


def load_tier_config(path: Optional[os.PathLike] = None) -> Optional[Dict[str, object]]:
    """Returns {'status': str, 'tiers': {pathway_id: float}} or None when the file does not exist."""
    p = config_path(path)
    if not p.exists():
        return None
    key = str(p.resolve())
    mtime = p.stat().st_mtime
    hit = _CACHE.get(key)
    if hit and hit[0] == mtime:
        return hit[1]
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Tier configuration '{p}' could not be read: {exc}") from exc
    tiers = raw.get("tiers") if isinstance(raw, dict) else None
    if not isinstance(tiers, dict) or not tiers:
        raise ValueError(f"Tier configuration '{p}' must contain a non-empty 'tiers' object.")
    clean: Dict[str, float] = {}
    for pid, val in tiers.items():
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or not (0.0 <= float(val) <= 1.0):
            raise ValueError(f"Tier for '{pid}' must be a finite number in [0, 1]; got {val!r}.")
        clean[str(pid)] = float(val)
    data = {"status": str(raw.get("status", "")), "tiers": clean, "path": str(p)}
    _CACHE[key] = (mtime, data)
    return data


def apply_tier_config(dlkg, path: Optional[os.PathLike] = None) -> bool:
    """Overrides guideline_rank_g (G_rank) of the pathways in `dlkg`. Returns True if a file was applied."""
    cfg = load_tier_config(path)
    if cfg is None:
        return False
    unknown = sorted(set(cfg["tiers"]) - set(dlkg.pathways))
    if unknown:
        raise ValueError(f"Tier configuration refers to unknown pathway ids: {unknown}")
    for pid, val in cfg["tiers"].items():
        dlkg.pathways[pid].guideline_rank_g = val
    return True


def tier_config_summary(path: Optional[os.PathLike] = None) -> Dict[str, str]:
    """Small, UI-friendly description of the tier source."""
    p = config_path(path)
    cfg = load_tier_config(p)
    if cfg is None:
        return {"source": "built-in defaults", "status": "PLACEHOLDER values (no tier file found)."}
    return {"source": p.name, "status": cfg["status"] or "Values supplied by the tier file."}
