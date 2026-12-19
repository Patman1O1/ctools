# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from enum import Enum


# ── `BuildType` Definiton ────────────────────────────────────────────────────
class BuildType(Enum):
    # ── Constants ────────────────────────────────────────────────────────────
    RELEASE = "Release"
    DEBUG = "Debug"
    REL_WITH_DEB_INFO = "RelWithDebInfo"
    MIN_SIZE_REL = "MinSizeRel"

    # ── Dunder Methods ───────────────────────────────────────────────────────
    def __str__(self) -> str: return self.value

    def __eq__(self, other: object) -> bool:
        return isinstance(other, BuildType) and self.value == other.value

    # ── Static Methods ───────────────────────────────────────────────────────
    @staticmethod
    def from_str(value: str) -> BuildType | None:
        if value == BuildType.RELEASE.value:
            return BuildType.RELEASE

        if value == BuildType.DEBUG.value:
            return BuildType.DEBUG
        
        if value == BuildType.REL_WITH_DEB_INFO.value:
            return BuildType.REL_WITH_DEB_INFO

        if value == BuildType.MIN_SIZE_REL.value:
            return BuildType.MIN_SIZE_REL

        return None

