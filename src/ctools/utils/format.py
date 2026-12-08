# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from typing import Final
from re import Pattern, compile

# ── Constants ────────────────────────────────────────────────────────────────
WORD_STR: Final[str] = r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+"

WORD_PATTERN : Final[Pattern[str]] = compile(WORD_STR)


# ── Functions ────────────────────────────────────────────────────────────────
def to_snake_case(string: str) -> str:
    return "_".join(WORD_PATTERN.findall(string)).lower()

def to_screaming_case(string: str) -> str:
    return "_".join(WORD_PATTERN.findall(string)).upper()

def to_pascal_case(string: str) -> str:
    return "".join(map(str.capitalize, WORD_PATTERN.findall(string)))
