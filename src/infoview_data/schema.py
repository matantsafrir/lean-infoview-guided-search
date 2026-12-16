"""Canonical records used between Lean extraction and model serialization."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any


SCHEMA_VERSION = "2.0.0"
METAVARIABLE_ID = re.compile(r"\?m\.\d+")


def normalize_metavariable_ids(value: Any) -> Any:
    """Replace unstable Lean metavariable numbers with local stable numbering."""
    replacements: dict[str, str] = {}

    def normalize(item: Any) -> Any:
        if isinstance(item, str):
            def replace(match: re.Match[str]) -> str:
                original = match.group(0)
                if original not in replacements:
                    replacements[original] = f"?m.{len(replacements)}"
                return replacements[original]

            return METAVARIABLE_ID.sub(replace, item)
        if isinstance(item, list):
            return [normalize(child) for child in item]
        if isinstance(item, dict):
            return {key: normalize(child) for key, child in item.items()}
        return item

    return normalize(value)


@dataclass(frozen=True)
class Hypothesis:
    """A local hypothesis displayed by the Infoview."""

    names: tuple[str, ...]
    type: str
    is_let: bool
    value: str | None

    @classmethod
    def from_raw(cls, raw: dict[str, Any]) -> Hypothesis:
        return cls(
            names=tuple(raw["names"]),
            type=raw["type"],
            is_let=raw["is_let"],
            value=raw.get("value"),
        )

    def to_lean_dict(self) -> dict[str, Any]:
        """Serialize only fields decoded from Lean's goal response."""
        return {
            "names": list(self.names),
            "type": self.type,
            "value": self.value,
        }


@dataclass(frozen=True)
class Goal:
    """A normalized goal, without unstable metavariable identifiers."""

    hypotheses: tuple[Hypothesis, ...]
    target: str
    pretty: str
    user_name: str | None = None
    goal_prefix: str = "⊢ "

    @classmethod
    def from_raw(cls, raw: dict[str, Any]) -> Goal:
        return cls(
            hypotheses=tuple(
                Hypothesis.from_raw(hypothesis) for hypothesis in raw["hyps"]
            ),
            target=raw["target"],
            pretty=raw["pretty"],
            user_name=raw.get("user_name"),
            goal_prefix=raw.get("goal_prefix", "⊢ "),
        )

    def to_lean_dict(self) -> dict[str, Any]:
        """Serialize only fields decoded from Lean's goal response."""
        return {
            "hypotheses": [
                hypothesis.to_lean_dict() for hypothesis in self.hypotheses
            ],
            "target": self.target,
            "user_name": self.user_name,
            "goal_prefix": self.goal_prefix,
        }


@dataclass(frozen=True)
class Diagnostic:
    """A normalized Lean diagnostic with unstable source positions removed."""

    severity: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {"severity": self.severity, "message": self.message}


def render_goals(goals: list[Goal]) -> str:
    """Render goals with simple tags for the eventual SFT target."""
    if not goals:
        return "<NO_GOALS>"

    rendered = ["<GOALS>"]
    for goal in goals:
        rendered.extend(("<GOAL>", goal.pretty, "</GOAL>"))
    rendered.append("</GOALS>")
    return "\n".join(rendered)


def render_infoview(goals: list[Goal], diagnostics: list[Diagnostic]) -> str:
    """Render the complete prediction target using stable machine-readable tags."""
    rendered = [render_goals(goals)]
    if not diagnostics:
        rendered.append("<NO_DIAGNOSTICS>")
    else:
        rendered.append("<DIAGNOSTICS>")
        for diagnostic in diagnostics:
            rendered.extend(
                (
                    f'<DIAGNOSTIC severity="{diagnostic.severity}">',
                    diagnostic.message,
                    "</DIAGNOSTIC>",
                )
            )
        rendered.append("</DIAGNOSTICS>")
    return "\n".join(rendered)
