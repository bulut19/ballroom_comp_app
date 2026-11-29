"""Temporary page for screens that later phases build."""
from __future__ import annotations

from app.ui import components as ui


def render(title: str, body: str) -> None:
    ui.html(ui.pagehead(title))
    ui.html(ui.placeholder("Coming in a later phase", body))
