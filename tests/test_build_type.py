# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from typing import Final

# Pip Imports
from ctools.models.cmake.build_error import BuildError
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

def test_build_type_static_methods_from_str_valid_strings() -> None:
    assert BuildType.from_str("Release") == BuildType.RELEASE
    assert BuildType.from_str("Debug") == BuildType.DEBUG
    assert BuildType.from_str("RelWithDebInfo") == BuildType.REL_WITH_DEB_INFO
    assert BuildType.from_str("MinSizeRel") == BuildType.MIN_SIZE_REL

def test_build_type_static_methods_from_str_invalid_strings() -> None:
    assert BuildType.from_str("release") == None
    assert BuildType.from_str("debug") == None
    assert BuildType.from_str("rel_with_deb_info") == None
    assert BuildType.from_str("min_size_rel") == None
    assert BuildType.from_str("none") == None
    assert BuildType.from_str("None") == None
    assert BuildType.from_str("") == None
    assert BuildType.from_str("123") == None
    assert BuildType.from_str("abc") == None
    assert BuildType.from_str("ABC") == None
