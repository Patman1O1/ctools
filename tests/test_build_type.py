# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from typing import Final

# Pip Imports
import pytest

# Local Imports
from ctools.models.cmake.build_type import BuildType


# ── Constants ────────────────────────────────────────────────────────────────
BUILD_TYPES: Final[list[BuildType]] = [
    BuildType.RELEASE,
    BuildType.DEBUG,
    BuildType.REL_WITH_DEB_INFO,
    BuildType.MIN_SIZE_REL
]


# ── Tests ────────────────────────────────────────────────────────────────────
def test_build_type_dunder_methods_str() -> None:
    assert BuildType.RELEASE.__str__() == "Release"
    assert BuildType.DEBUG.__str__() == "Debug"
    assert BuildType.MIN_SIZE_REL.__str__() == "MinSizeRel"
    assert BuildType.REL_WITH_DEB_INFO.__str__() == "RelWithDebInfo"

def test_build_type_dunder_methods_eq_true_cases() -> None:
    assert BuildType.RELEASE == BuildType.RELEASE
    assert BuildType.DEBUG == BuildType.DEBUG
    assert BuildType.MIN_SIZE_REL == BuildType.MIN_SIZE_REL
    assert BuildType.REL_WITH_DEB_INFO == BuildType.REL_WITH_DEB_INFO

def test_build_type_dunder_methods_eq_false_cases() -> None:
    for i in range(0, len(BUILD_TYPES)):
        for j in range(i + 1, len(BUILD_TYPES)):
            assert BUILD_TYPES[i] != BUILD_TYPES[j]

