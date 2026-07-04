from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RenderedChallenge:
    public_payload: dict[str, Any]
    private_answer: str
    metadata: dict[str, Any] = field(default_factory=dict)
