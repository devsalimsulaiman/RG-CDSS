"""Streamlit-version compatibility helpers (the full-width keyword changed in Streamlit 1.50)."""
from __future__ import annotations

import streamlit as st


def _ver(v: str):
    out = []
    for part in str(v).split(".")[:2]:
        out.append(int("".join(ch for ch in part if ch.isdigit()) or 0))
    return tuple(out + [0] * (2 - len(out)))


NEW_WIDTH_API = _ver(getattr(st, "__version__", "0.0")) >= (1, 50)


def call_stretch(fn, *args, **kwargs):
    attempts = [{"width": "stretch"}, {"use_container_width": True}, {}] if NEW_WIDTH_API else [{"use_container_width": True}, {}]
    last = None
    for extra in attempts:
        try:
            return fn(*args, **extra, **kwargs)
        except TypeError as exc:  # unknown keyword in this Streamlit version
            last = exc
    raise last


def show_df(df, **kwargs):
    return call_stretch(st.dataframe, df, hide_index=True, **kwargs)


def show_plot(fig, **kwargs):
    return call_stretch(st.plotly_chart, fig, config={"displaylogo": False}, **kwargs)
