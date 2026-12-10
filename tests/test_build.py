"""
Builds every generated project with CMake to prove the templates are valid.

These are slow and need CMake (at least the version ctools targets), Ninja,
and C/C++ compilers new enough for the configured standards, so they only run
with `pytest -m build`.
"""
# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from pathlib import Path
import re
import shutil
import subprocess
import sys

# Pip Imports
import pytest

# Local Imports
from ctools.models import languages
from ctools.models.project import PROJECT_TYPES


pytestmark = pytest.mark.build


def _cmake_version() -> tuple[int, ...] | None:
    if shutil.which("cmake") is None:
        return None
    out = subprocess.run(["cmake", "--version"], capture_output=True,
                         text=True).stdout
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", out)
    return tuple(map(int, match.groups())) if match else None


REQUIRED = tuple(map(int, languages.CMAKE.version.split(".")))
FOUND = _cmake_version()

if FOUND is None or FOUND < REQUIRED:
    pytest.skip(f"needs CMake >= {languages.CMAKE.version}, found {FOUND}",
                allow_module_level=True)


@pytest.mark.parametrize("lang", [languages.C, languages.CPP], ids=str)
@pytest.mark.parametrize("type", PROJECT_TYPES)
def test_generated_project_builds(render, tmp_path: Path, type, lang):
    src = render(type=type, language=lang)
    build = tmp_path / "build"
    generator = ["-G", "Ninja"] if shutil.which("ninja") else []

    for cmd in (["cmake", "-S", str(src), "-B", str(build), *generator],
                ["cmake", "--build", str(build)]):
        result = subprocess.run(cmd, capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("lang", [languages.C, languages.CPP], ids=str)
def test_ctools_run_finds_built_executable(render, lang):
    """`ctools run` reads the targets of a real build from the file API."""
    src = render(type="Executable", language=lang)
    build = src / "build" / "Release"
    generator = ["-G", "Ninja"] if shutil.which("ninja") else []

    for cmd in (["cmake", "-S", str(src), "-B", str(build), *generator,
                 "-DCMAKE_BUILD_TYPE=Release"],
                ["cmake", "--build", str(build)]):
        result = subprocess.run(cmd, capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr

    result = subprocess.run([sys.executable, "-m", "ctools.main", "run",
                             "-p", str(src)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Hello world!\n"


@pytest.mark.parametrize("lang", [languages.C, languages.CPP], ids=str)
@pytest.mark.parametrize("type", PROJECT_TYPES)
def test_ctools_ctest_runs_generated_tests(render, type, lang):
    """
    With BUILD_TESTS on, `ctest` in the build directory finds the Google
    Test cases. Needs Google Test installed where find_package can see it.
    """
    src = render(type=type, language=lang)
    build = src / "build" / "Debug"
    generator = ["-G", "Ninja"] if shutil.which("ninja") else []

    configure = subprocess.run(
        ["cmake", "-S", str(src), "-B", str(build), *generator,
         "-DCMAKE_BUILD_TYPE=Debug", "-DBUILD_TESTS=ON"],
        capture_output=True, text=True)
    if "Could NOT find GTest" in configure.stderr:
        pytest.skip("Google Test is not installed")
    assert configure.returncode == 0, configure.stdout + configure.stderr
    result = subprocess.run(["cmake", "--build", str(build)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr

    result = subprocess.run([sys.executable, "-m", "ctools.main", "ctest",
                             "-p", str(src), "--", "--no-tests=error"],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "MyLib.Builds" in result.stdout
    assert "100% tests passed out of 1" in result.stdout
