# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from enum import Enum

# ── `BuildType` Definiton ────────────────────────────────────────────────────
class BuildType(Enum):
    # ── Constants ────────────────────────────────────────────────────────────
    RELEASE = 0
    DEBUG = 1
    REL_WITH_DEB_INFO = 2
    MIN_SIZE_REL = 3

    # ── Special Methods ──────────────────────────────────────────────────────
    def __eq__(self, other: object) -> bool:
        return isinstance(other, BuildType) and self.value == other.value

    def __str__(self) -> str:
        if self.value == 0:
            return "Release"
        elif self.value == 1:
            return "Debug"
        elif self.value == 2:
            return "RelWithDebInfo"
        else:
            return "MinSizeRel"
