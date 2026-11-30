"""Packaged default EV vehicle and charging connector catalog resources."""

from __future__ import annotations

from importlib.resources import files


def read_catalog_text() -> str:
    """Return the raw JSON text of the packaged EV vehicle/connector catalog."""
    return (
        files("robot_core.defaults.vehicles")
        .joinpath("catalog.json")
        .read_text(encoding="utf-8")
    )


__all__ = ["read_catalog_text"]
