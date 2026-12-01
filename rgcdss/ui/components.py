"""
rgcdss/ui/components.py
-----------------------
Pure HTML builders (no Streamlit import) so that they can be unit-tested. Every dynamic string is
HTML-escaped. Status is always expressed by icon + text (never colour alone).
"""
from __future__ import annotations

from html import escape
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .theme import CHART_COLOURS

STATUS_CSS = {"PRIMARY_VERIFIED": "status-safe", "SUBSTITUTION_CANDIDATES": "status-sub", "CRISIS_ESCALATION": "status-crisis"}


def chip(text: str, kind: str = "", bold: Optional[str] = None) -> str:
    cls = f"chip chip-{kind}" if kind else "chip"
    inner = escape(text) + (f" <b>{escape(bold)}</b>" if bold is not None else "")
    return f'<span class="{cls}">{inner}</span>'


def page_header(icon: str, title: str, subtitle: str, version: str) -> str:
    return (
        '<div class="page-head"><div>'
        f'<h1 class="page-title"><span aria-hidden="true">{icon}</span> {escape(title)}</h1>'
        f'<p class="page-sub">{escape(subtitle)}</p></div>'
        f'<span class="pill pill-teal" title="Software version">v{escape(version)}</span></div>'
    )


def research_ribbon() -> str:
    return (
        '<div class="ribbon" role="note"><span aria-hidden="true">🔬</span><span><b>Research prototype — not for clinical use.</b> '
        "Synthetic patients and inventory, illustrative rules, simulation only. Nothing is ordered or sent, and outputs are "
        "not treatment recommendations.</span></div>"
    )


def status_card(status: str, meta: Dict[str, str]) -> str:
    return (
        f'<div class="status {STATUS_CSS.get(status, "")}" role="status" aria-live="polite">'
        f'<div class="status-icon" aria-hidden="true">{meta["icon"]}</div><div>'
        f'<div class="status-kicker">{escape(status)} · {escape(meta["label"])}</div>'
        f'<div class="status-head">{escape(meta["headline"])}</div>'
        f'<div class="status-next">{escape(meta["next_step"])}</div></div></div>'
    )


def pipeline(counts: Dict[str, int], n_ranked: int, primary_verified: bool) -> str:
    considered = max(1, counts["considered"])
    steps = [
        ("Considered", counts["considered"], "p₀ + curated Alternative_To candidates" if not primary_verified else "primary order p₀ only"),
        ("Cleared safety gate", counts["safety_cleared"], f"{counts['safety_blocked']} blocked (UNSAFE / UNKNOWN)"),
        ("Operationally executable", counts["feasible"], f"{counts['resource_blocked']} masked by Algorithm 1"),
        ("Presented to clinician", n_ranked, "ranked by Eq. (3); sign-off required"),
    ]
    cells = []
    for k, n, d in steps:
        pct = int(round(100 * n / considered))
        cells.append(
            f'<div class="pipe-step" role="listitem" aria-label="{escape(k)}: {n}"><div class="pipe-k">{escape(k)}</div>'
            f'<div class="pipe-n">{n}</div><div class="pipe-d">{escape(d)}</div>'
            f'<div class="pipe-bar" aria-hidden="true"><span style="width:{pct}%"></span></div></div>'
        )
    return f'<div class="pipe" role="list" aria-label="Decision pipeline">{"".join(cells)}</div>'


def option_card(rank: int, name: str, regimen: str, score: float, parts: Sequence[Tuple[str, float, str]],
                location: str, tags: Iterable[str]) -> str:
    """parts: (label, weighted contribution, colour key) - contributions sum to the score."""
    bars = "".join(
        f'<span style="width:{max(0.0, v) * 100:.1f}%;background:{CHART_COLOURS[c]}" title="{escape(lbl)}: {v:.3f}"></span>'
        for lbl, v, c in parts
    )
    legend = "".join(f'<span><i style="background:{CHART_COLOURS[c]}"></i>{escape(lbl)} {v:.3f}</span>' for lbl, v, c in parts)
    tag_html = "".join(chip("⚠ " + t, "warn") for t in tags)
    return (
        f'<div class="opt" role="group" aria-label="Rank {rank}: {escape(name)}, score {score:.3f}">'
        f'<div class="opt-head"><span class="rank">#{rank}</span><span class="opt-name">{escape(name)}</span>'
        f'<span class="opt-score">Score {score:.3f}</span></div>'
        f'<div class="opt-reg">{escape(regimen)} · stored at {escape(location)}</div>'
        f'<div class="stack" aria-hidden="true">{bars}</div><div class="legend">{legend}</div>'
        + (f'<div class="tags">{tag_html}</div>' if tag_html else "")
        + "</div>"
    )


def blocked_card(drug: str, stage: str, reasons: List[str], technical: Optional[str] = None) -> str:
    if "UNKNOWN" in stage:
        cls, badge = "blk blk-unknown", chip("❔ Layer 1 · UNKNOWN (missing / unverified data)", "unknown")
    elif stage.startswith("Layer 1"):
        cls, badge = "blk", chip("⛔ Layer 1 · UNSAFE", "bad")
    else:
        cls, badge = "blk blk-res", chip("📦 Layer 2 · not executable", "warn")
    items = "".join(f"<li>{escape(r)}</li>" for r in reasons)
    tech = f'<div class="muted">Code: <code>{escape(technical)}</code></div>' if technical else ""
    return f'<div class="{cls}"><div class="blk-name">{escape(drug)}</div>{badge}<ul>{items}</ul>{tech}</div>'


def kpi(label: str, value: str, detail: str = "") -> str:
    return (f'<div class="kpi"><div class="kpi-k">{escape(label)}</div><div class="kpi-v">{escape(value)}</div>'
            f'<div class="kpi-d">{escape(detail)}</div></div>')


def section(title: str) -> str:
    return f'<div class="section-title">{escape(title)}</div>'
