# ── Imports ──────────────────────────────────────────────────────────────────
# Pip Imports
import pytest

# Local Imports
from ctools.models.cmake.build_type import BuildType


# ── Tests ────────────────────────────────────────────────────────────────────
def test_build_type_dunder_methods_str() -> None:
    assert BuildType.RELEASE.__str__() == "Release"
    assert BuildType.DEBUG.__str__() == "Debug"
    assert BuildType.MIN_SIZE_REL.__str__() == "MinSizeRel"
    assert BuildType.REL_WITH_DEB_INFO.__str__() == "RelWithDebInfo"



