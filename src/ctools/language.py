# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from typing import Any


# ── `Language` Definition ────────────────────────────────────────────────────
class Language:
    # ── Fields ───────────────────────────────────────────────────────────────
    name: str
    args: tuple[Any, ...]

    # ── Dunder Methods ───────────────────────────────────────────────────────
    def __init__(self, name: str, *args: Any, **kwargs: Any) -> None:
        self.name = name
        self.args = args

        for key, value in kwargs.items():
            setattr(self, key, value)

    def __getattr__(self, name: str) -> Any:
        raise AttributeError(
            f"{type(self).__name__!r} has no attribute {name!r}"
        )

    def __str__(self) -> str: return self.name

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Language) and vars(self) == vars(other)
