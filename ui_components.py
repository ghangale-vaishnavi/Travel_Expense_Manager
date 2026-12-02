"""Reusable styled UI components for Smart Travel Expense Manager."""

from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
CSS_PATH = ASSETS_DIR / "styles.css"
LOGO_PATH = ASSETS_DIR / "logo.png"


def inject_custom_css() -> None:
    """Load custom CSS from assets/styles.css into the Streamlit app."""
    if CSS_PATH.exists():
        css_text = CSS_PATH.read_text(encoding="utf-8")
        st.markdown(f"<style>{css_text}</style>", unsafe_allow_html=True)


def render_page_header(eyebrow: str, title: str, subtitle: str) -> None:
    """Render a consistent commercial SaaS page header banner."""
    st.markdown(
        f"""
        <div class="vl-page-header">
            <div class="vl-page-eyebrow">{html.escape(eyebrow)}</div>
            <h1 class="vl-page-title">{html.escape(title)}</h1>
            <p class="vl-page-subtitle">{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    delta: str = "",
    icon: str = "◈",
    icon_tone: str = "purple",
    delta_tone: str = "neutral",
) -> None:
    """Render a glassmorphic KPI metric card with an icon and sub-label."""
    tone_class = f" {icon_tone}" if icon_tone in {"cyan", "teal", "amber", "rose"} else ""
    delta_class = (
        f" {delta_tone}" if delta_tone in {"positive", "warning", "negative"} else ""
    )
    delta_html = (
        f'<div class="vl-kpi-delta{delta_class}">{html.escape(delta)}</div>'
        if delta
        else ""
    )
    st.markdown(
        f"""
        <div class="vl-kpi-card">
            <div class="vl-kpi-top">
                <span class="vl-kpi-label">{html.escape(label)}</span>
                <span class="vl-kpi-icon{tone_class}">{html.escape(icon)}</span>
            </div>
            <div class="vl-kpi-value">{html.escape(value)}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_status_badge(status: str) -> str:
    """Return HTML for a trip status pill badge."""
    cls_map = {
        "Planned": "vl-badge-planned",
        "Ongoing": "vl-badge-ongoing",
        "Completed": "vl-badge-completed",
    }
    cls = cls_map.get(status, "vl-badge-planned")
    return f'<span class="vl-badge {cls}">{html.escape(status)}</span>'


def render_progress_bar_html(utilization_pct: float) -> str:
    """Return HTML for a color-coded utilization progress bar."""
    clamped = max(0.0, min(100.0, float(utilization_pct)))
    if utilization_pct > 100.0:
        fill = "linear-gradient(90deg, #f43f5e, #fb7185)"
    elif utilization_pct >= 85.0:
        fill = "linear-gradient(90deg, #f59e0b, #fbbf24)"
    else:
        fill = "linear-gradient(90deg, #7c3aed, #38bdf8)"
    return (
        '<div class="vl-progress-track">'
        f'<div class="vl-progress-fill" style="width: {clamped:.1f}%; background: {fill};"></div>'
        "</div>"
    )


def render_empty_state(title: str, description: str) -> None:
    """Render an informative empty-state card."""
    st.markdown(
        f"""
        <div class="vl-empty-state">
            <div class="vl-empty-title">{html.escape(title)}</div>
            <p class="vl-empty-desc">{html.escape(description)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_insight_card(card: dict[str, str]) -> None:
    """Render a smart insight recommendation card."""
    severity = card.get("severity", "info")
    if severity not in {"critical", "warning", "info", "success"}:
        severity = "info"
    badge_cls = f"vl-badge-{severity}"
    st.markdown(
        f"""
        <div class="vl-insight-card {severity}">
            <div class="vl-card-header">
                <div>
                    <div class="vl-card-title">{html.escape(card.get('title', ''))}</div>
                    <div class="vl-insight-highlight">{html.escape(card.get('metric_highlight', ''))}</div>
                </div>
                <span class="vl-badge {badge_cls}">{html.escape(card.get('category_tag', 'Insight'))}</span>
            </div>
            <div style="font-size: 0.88rem; color: #e2e8f0; line-height: 1.5;">
                {html.escape(card.get('summary', ''))}
            </div>
            <div class="vl-insight-rec">
                <strong>Recommendation:</strong> {html.escape(card.get('recommendation', ''))}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
