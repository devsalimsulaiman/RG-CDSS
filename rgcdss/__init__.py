"""RG-CDSS: non-clinical reference implementation of a resource-gated, safety-first sepsis
decision-support specification built on a Dual-Layer Knowledge Graph (DL-KG).

Synthetic data and illustrative rules only. Not a medical device; not for clinical use.
"""
from pathlib import Path as _Path

try:
    __version__ = (_Path(__file__).resolve().parent.parent / "VERSION").read_text(encoding="utf-8").strip() or "dev"
except OSError:  # pragma: no cover
    __version__ = "dev"
