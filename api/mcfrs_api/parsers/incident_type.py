"""County incident types. Stub: tests/test_incident_types.py describes it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class IncidentType:
    code: str
    description: str
    response_plan: str
    priority: int
    police_incident: str | None
    response_package: str


INCIDENT_TYPES: tuple[IncidentType, ...] = ()


def find_incident_types(text: str) -> tuple[IncidentType, ...]:
    raise NotImplementedError


def descriptions() -> tuple[str, ...]:
    raise NotImplementedError


def incident_family(description: str) -> str:
    raise NotImplementedError


def families() -> tuple[str, ...]:
    raise NotImplementedError


def find_family(text: str) -> tuple[IncidentType, ...]:
    raise NotImplementedError
