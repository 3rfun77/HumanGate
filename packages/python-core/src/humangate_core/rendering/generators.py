from __future__ import annotations

import random
import secrets
import string
from html import escape

from humangate_core.domain.enums import Difficulty
from humangate_core.rendering.types import RenderedChallenge


class MathChallengeGenerator:
    def create(self, difficulty: Difficulty) -> RenderedChallenge:
        rng = random.SystemRandom()
        if difficulty == Difficulty.easy:
            left = rng.randint(1, 9)
            right = rng.randint(1, 9)
            operator = "+"
        elif difficulty == Difficulty.hard:
            left = rng.randint(12, 49)
            right = rng.randint(2, 12)
            operator = rng.choice(["+", "-", "*"])
        else:
            left = rng.randint(5, 24)
            right = rng.randint(2, 12)
            operator = rng.choice(["+", "-"])

        answer = _calculate(left, right, operator)
        return RenderedChallenge(
            public_payload={
                "kind": "math",
                "prompt": f"{left} {operator} {right} = ?",
                "input_type": "text",
            },
            private_answer=str(answer),
            metadata={"left": left, "right": right, "operator": operator},
        )


class TextImageChallengeGenerator:
    def create(self, difficulty: Difficulty) -> RenderedChallenge:
        length = 5 if difficulty == Difficulty.easy else 6
        if difficulty == Difficulty.hard:
            length = 7
        alphabet = string.ascii_uppercase + string.digits
        answer = "".join(secrets.choice(alphabet) for _ in range(length))
        svg = _build_svg(answer, difficulty)
        return RenderedChallenge(
            public_payload={
                "kind": "text_image",
                "svg": svg,
                "input_type": "text",
            },
            private_answer=answer,
            metadata={"length": length},
        )


def normalize_answer(answer: str) -> str:
    return "".join(answer.strip().upper().split())


def _calculate(left: int, right: int, operator: str) -> int:
    if operator == "+":
        return left + right
    if operator == "-":
        return left - right
    if operator == "*":
        return left * right
    raise ValueError(f"Unsupported operator: {operator}")


def _build_svg(answer: str, difficulty: Difficulty) -> str:
    rng = random.SystemRandom()
    width = 220
    height = 82
    line_count = 7 if difficulty != Difficulty.hard else 13
    dot_count = 55 if difficulty != Difficulty.hard else 90
    chars = []
    spacing = width // (len(answer) + 1)
    for index, char in enumerate(answer, start=1):
        x = spacing * index + rng.randint(-5, 5)
        y = rng.randint(43, 59)
        rotation = rng.randint(-19, 19)
        color = rng.choice(["#143642", "#1f7a8c", "#6a4c93", "#8f2d56", "#273043"])
        chars.append(
            f'<text x="{x}" y="{y}" transform="rotate({rotation} {x} {y})" '
            f'font-size="34" font-family="monospace" font-weight="700" '
            f'fill="{color}">{escape(char)}</text>'
        )

    lines = []
    for _ in range(line_count):
        lines.append(
            f'<path d="M {rng.randint(0, width)} {rng.randint(0, height)} '
            f'C {rng.randint(0, width)} {rng.randint(0, height)}, '
            f'{rng.randint(0, width)} {rng.randint(0, height)}, '
            f'{rng.randint(0, width)} {rng.randint(0, height)}" '
            f'stroke="{rng.choice(["#d72638", "#3f88c5", "#f49d37", "#140f2d"])}" '
            f'stroke-width="{rng.choice([1, 2])}" fill="none" opacity="0.45"/>'
        )

    dots = []
    for _ in range(dot_count):
        dots.append(
            f'<circle cx="{rng.randint(0, width)}" cy="{rng.randint(0, height)}" '
            f'r="{rng.choice([1, 1, 2])}" fill="{rng.choice(["#111", "#555", "#999"])}" '
            f'opacity="0.25"/>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="CAPTCHA challenge">'
        '<defs><linearGradient id="bg" x1="0" x2="1" y1="0" y2="1">'
        '<stop offset="0%" stop-color="#f8fafc"/>'
        '<stop offset="100%" stop-color="#dfe7fd"/>'
        "</linearGradient></defs>"
        '<rect width="100%" height="100%" rx="8" fill="url(#bg)"/>'
        f'{"".join(dots)}{"".join(lines)}{"".join(chars)}'
        "</svg>"
    )
