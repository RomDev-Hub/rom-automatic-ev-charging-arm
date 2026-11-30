"""The two locale files, the single source of every displayed string (REQ-I18N-001)."""

import json
import re
from importlib.resources import files

from robot_core.mission.machine import Phase

LOCALES = files("robot_core") / "locales"
PARAMETER = re.compile(r"\{(\w+)\}")
FORBIDDEN_CONTROL_LABELS = ("e-stop", "emergency stop", "dừng khẩn cấp")


def messages(language: str) -> dict[str, str]:
    text = (LOCALES / f"{language}.json").read_text(encoding="utf-8")
    loaded: dict[str, str] = json.loads(text)
    return loaded


def test_both_locales_have_the_same_keys() -> None:
    """REQ-I18N-002: no key exists in one language only."""
    assert sorted(messages("vi")) == sorted(messages("en"))


def test_each_key_takes_the_same_parameters_in_both_locales() -> None:
    """REQ-I18N-002: a `{name}` parameter is filled the same way in vi and en."""
    vi, en = messages("vi"), messages("en")
    differing = {
        key: (PARAMETER.findall(vi[key]), PARAMETER.findall(en[key]))
        for key in vi.keys() & en.keys()
        if set(PARAMETER.findall(vi[key])) != set(PARAMETER.findall(en[key]))
    }

    assert differing == {}


def test_every_mission_phase_has_a_translated_name() -> None:
    """Every Phase enum entry has a matching `phase.name.*` translation key."""
    vi = messages("vi")
    missing = [
        f"phase.name.{phase.value.lower()}"
        for phase in Phase
        if f"phase.name.{phase.value.lower()}" not in vi
    ]
    assert missing == []


def test_hmi_controls_never_label_software_estop() -> None:
    """REQ-I18N-009, REQ-HMI-020: forbid E-Stop labels on software HMI controls."""
    for lang in ("vi", "en"):
        for key, text in messages(lang).items():
            if not key.startswith("hmi."):
                continue
            lowered = text.lower()
            for forbidden in FORBIDDEN_CONTROL_LABELS:
                assert forbidden not in lowered, f"{lang}:{key}={text!r}"
