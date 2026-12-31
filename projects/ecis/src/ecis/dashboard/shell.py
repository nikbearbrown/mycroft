from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

NAV: dict[str, list[tuple[str, str]]] = {
    "Predictions": [
        ("Forecast", "forecast"),
        ("What-if", "whatif"),
        ("Confusion", "confusion"),
        ("Experiments", "experiments"),
        ("Portfolio", "portfolio"),
        ("Validation", "validation"),
    ],
    "Signals": [
        ("Explorer", "explorer"),
        ("Company", "company"),
        ("Annotations", "annotations"),
        ("RAG", "rag"),
        ("Correlation", "correlation"),
        ("Confidence", "confidence"),
        ("Impact", "impact"),
    ],
    "Models": [
        ("Readers", "readers"),
        ("LLM comparison", "models"),
        ("Calibration", "calibration"),
        ("Guidance models", "guidance"),
        ("Time series", "timeseries"),
        ("Forecasting", "forecasting"),
        ("Graph models", "graph"),
        ("Attention", "attention"),
    ],
    "Analytics": [
        ("Business", "analytics"),
        ("Depth", "depth"),
        ("Reliability", "reliability"),
        ("Intelligence", "intelligence"),
        ("Embeddings", "embeddings"),
        ("Sector overview", "sector"),
    ],
    "Monitoring": [
        ("Data quality", "data_quality"),
        ("Quality", "quality"),
        ("Agents", "agents"),
        ("Approvals", "approvals"),
        ("Governance", "governance"),
    ],
    "Settings": [
        ("Appearance", "settings"),
    ],
}

DARK = {
    "bg": "#0f1419",
    "surface": "#1a222c",
    "surface2": "#243040",
    "ink": "#e8eef4",
    "muted": "#8b9aab",
    "accent": "#3d9b8f",
    "accent2": "#c4a35a",
    "raised": "#3d9b8f",
    "lowered": "#c45c5c",
    "maintained": "#7a8fa3",
    "grid": "#2a3544",
}

LIGHT = {
    "bg": "#f6f7f9",
    "surface": "#ffffff",
    "surface2": "#eef1f5",
    "ink": "#1b2430",
    "muted": "#5c6b7a",
    "accent": "#2f7a70",
    "accent2": "#a67c2d",
    "raised": "#2f7a70",
    "lowered": "#b04a4a",
    "maintained": "#5a6e82",
    "grid": "#d5dce4",
}


def plotly_layout(colors: dict) -> dict:
    return dict(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans, sans-serif", color=colors["ink"], size=13),
        margin=dict(l=40, r=20, t=48, b=40),
        xaxis=dict(gridcolor=colors["grid"], zeroline=False),
        yaxis=dict(gridcolor=colors["grid"], zeroline=False),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
    )


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def pdf_bytes(title: str, lines: list[str]) -> bytes:
    body = [title, ""] + [ln[:90] for ln in lines[:40]]
    content_lines = ["BT", "/F1 12 Tf", "50 750 Td"]
    first = True
    for ln in body:
        safe = ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if first:
            content_lines.append(f"({safe}) Tj")
            first = False
        else:
            content_lines.append(f"0 -16 Td ({safe}) Tj")
    content_lines.append("ET")
    stream = "\n".join(content_lines).encode("latin-1", errors="replace")
    objs = []
    objs.append(b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n")
    objs.append(b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n")
    objs.append(
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
    )
    objs.append(b"4 0 obj << /Length " + str(len(stream)).encode() + b" >> stream\n" + stream + b"\nendstream endobj\n")
    objs.append(b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n")
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref = len(out)
    out.extend(f"xref\n0 {len(objs)+1}\n".encode())
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(f"trailer << /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(out)


def export_buttons(df: pd.DataFrame, stem: str) -> None:
    if df is None or df.empty:
        return
    c1, c2 = st.columns(2)
    with c1:
        st.download_button("CSV", csv_bytes(df), file_name=f"{stem}.csv", mime="text/csv", key=f"csv_{stem}")
    with c2:
        lines = [", ".join(map(str, row)) for row in df.head(30).astype(str).values.tolist()]
        st.download_button("PDF", pdf_bytes(stem, [", ".join(df.columns.astype(str))] + lines),
                           file_name=f"{stem}.pdf", mime="application/pdf", key=f"pdf_{stem}")


def render_sidebar() -> tuple[str, str, dict, dict]:
    if "theme" not in st.session_state:
        st.session_state["theme"] = "dark"
    dark = st.sidebar.checkbox("Dark mode", value=st.session_state["theme"] == "dark")
    st.session_state["theme"] = "dark" if dark else "light"
    colors = DARK if dark else LIGHT
    section = st.sidebar.selectbox("Section", list(NAV), key="nav_section")
    labels = [item[0] for item in NAV[section]]
    choice = st.sidebar.radio("View", labels, key=f"nav_view_{section}")
    page = dict(NAV[section])[choice]
    st.sidebar.caption("Predictions · Signals · Models · Analytics · Monitoring · Settings")
    return section, page, plotly_layout(colors), colors
