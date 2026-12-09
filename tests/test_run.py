"""
Tests for `ctools run`, `ctools test` and the CMake file API reader behind
them. Builds are faked by writing file API replies by hand, with the Python
interpreter standing in for the built executables.
"""
# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from pathlib import Path
import json
import os
import sys

# Pip Imports
import pytest

# Local Imports
from ctools.cli import cli
from ctools.utils import cmake
from ctools.utils.cmake import BuildError


PYTHON = sys.executable


# ── Helpers ──────────────────────────────────────────────────────────────────
def write_reply(build_dir: Path, targets: list[dict],
                configs: tuple[str, ...] = ("Release",),
                index_name: str = "index-2026-01-01T00-00-00-0000.json"
                ) -> Path:
    """
    Writes a CMake file API reply into 'build_dir'. Each target is a dict
    with a 'name' and optionally 'type', 'path', 'links' and 'deps'.
    """
    reply = build_dir / cmake.REPLY_DIR
    reply.mkdir(parents=True, exist_ok=True)

    entries = []
    for i, t in enumerate(targets):
        data = {"name": t["name"], "type": t.get("type", "EXECUTABLE"),
                "dependencies": [{"id": d} for d in t.get("deps", [])],
                "link": {"commandFragments": [
                    {"fragment": f, "role": "libraries"}
                    for f in t.get("links", [])]}}
        if "path" in t:
            data["artifacts"] = [{"path": str(t["path"])}]
        (reply / f"target-{i}.json").write_text(json.dumps(data))
        entries.append({"name": t["name"], "id": f"{t['name']}::@1",
                        "jsonFile": f"target-{i}.json"})

    codemodel = {"paths": {"build": str(build_dir), "source": "src"},
                 "configurations": [{"name": c, "targets": entries}
                                    for c in configs]}
    (reply / "codemodel-v2-1.json").write_text(json.dumps(codemodel))
    index = {"objects": [{"kind": "codemodel",
                          "version": {"major": 2, "minor": 3},
                          "jsonFile": "codemodel-v2-1.json"}]}
    (reply / index_name).write_text(json.dumps(index))
    return build_dir


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    """A project with a Release build of one app and two gtest targets."""
    monkeypatch.chdir(tmp_path)
    write_reply(tmp_path / "build" / "Release", [
        {"name": "app", "path": PYTHON},
        {"name": "lib", "type": "SHARED_LIBRARY", "path": "lib/liblib.so"},
        {"name": "unit_test", "path": PYTHON,
         "links": ["/conan/p/gtest/lib/libgtest_main.a"]},
        {"name": "mock_test", "path": PYTHON,
         "links": ["/conan/p/gtest/lib/libgmock.a"]},
    ])
    return tmp_path


def invoke(runner, *args):
    return runner.invoke(cli, list(args))


# ── find_build_dir ───────────────────────────────────────────────────────────
def test_find_build_dir_prefers_requested_type(tmp_path):
    write_reply(tmp_path / "build" / "Release", [])
    write_reply(tmp_path / "build" / "Debug", [])
    assert cmake.find_build_dir(tmp_path, "Debug") == tmp_path / "build" / "Debug"


def test_find_build_dir_picks_newest(tmp_path):
    old = write_reply(tmp_path / "build" / "Release", [])
    new = write_reply(tmp_path / "build" / "Debug", [])
    index = next((old / cmake.REPLY_DIR).glob("index-*.json"))
    os.utime(index, (0, 0))
    assert cmake.find_build_dir(tmp_path) == new


def test_find_build_dir_multi_config(tmp_path):
    write_reply(tmp_path / "build", [], configs=("Debug", "Release"))
    assert cmake.find_build_dir(tmp_path) == tmp_path / "build"


def test_find_build_dir_missing(tmp_path):
    with pytest.raises(BuildError, match="conan build"):
        cmake.find_build_dir(tmp_path)
    with pytest.raises(BuildError, match="No Debug build"):
        cmake.find_build_dir(tmp_path, "Debug")


# ── load_targets ─────────────────────────────────────────────────────────────
def test_load_targets_keeps_executables(project):
    targets = cmake.load_targets(project / "build" / "Release")
    assert [(t.name, t.is_test) for t in targets] == [
        ("app", False), ("mock_test", True), ("unit_test", True)]


def test_load_targets_relative_paths_and_deps(tmp_path):
    build = write_reply(tmp_path, [
        {"name": "tool", "path": "bin/tool"},
        {"name": "suite", "path": "bin/suite", "deps": ["gtest::@6890"]},
        {"name": "not_built_yet"},
    ])
    tool, suite = sorted(cmake.load_targets(build), key=lambda t: t.name,
                         reverse=True)
    assert tool.path == tmp_path / "bin" / "tool" and not tool.is_test
    assert suite.is_test and not suite.is_built


def test_load_targets_uses_newest_index(tmp_path):
    write_reply(tmp_path, [{"name": "old", "path": "bin/old"}],
                index_name="index-2025-01-01T00-00-00-0000.json")
    write_reply(tmp_path, [{"name": "new", "path": "bin/new"}],
                index_name="index-2026-06-01T00-00-00-0000.json")
    assert [t.name for t in cmake.load_targets(tmp_path)] == ["new"]


def test_load_targets_without_codemodel(tmp_path):
    reply = tmp_path / cmake.REPLY_DIR
    reply.mkdir(parents=True)
    (reply / "index-1.json").write_text(json.dumps({"objects": []}))
    with pytest.raises(BuildError, match="cmake_file_api"):
        cmake.load_targets(tmp_path)


def test_load_targets_bad_json(tmp_path):
    reply = tmp_path / cmake.REPLY_DIR
    reply.mkdir(parents=True)
    (reply / "index-1.json").write_text("{not json")
    with pytest.raises(BuildError, match="Could not read"):
        cmake.load_targets(tmp_path)


# ── run_environment ──────────────────────────────────────────────────────────
def test_run_environment_without_script(tmp_path):
    assert cmake.run_environment(tmp_path) == dict(os.environ)


@pytest.mark.skipif(sys.platform == "win32", reason="uses conanrun.sh")
def test_run_environment_loads_conanrun(tmp_path):
    generators = tmp_path / "generators"
    generators.mkdir()
    (generators / "conanrun.sh").write_text(
        'echo noise\nexport CTOOLS_FOO="a b=c"\n')
    assert cmake.run_environment(tmp_path)["CTOOLS_FOO"] == "a b=c"


@pytest.mark.skipif(sys.platform == "win32", reason="uses conanrun.sh")
def test_run_environment_broken_script(tmp_path):
    generators = tmp_path / "generators"
    generators.mkdir()
    (generators / "conanrun.sh").write_text("exit 4\n")
    with pytest.raises(BuildError, match="conanrun.sh"):
        cmake.run_environment(tmp_path)


# ── ctools run ───────────────────────────────────────────────────────────────
def test_help_lists_run_and_test(runner):
    result = invoke(runner, "--help")
    assert "run" in result.output and "test" in result.output


def test_run_list(runner, project):
    result = invoke(runner, "run", "--list")
    assert result.exit_code == 0
    assert result.output == f"app\t{PYTHON}\n"


def test_run_only_app_passes_args_and_exit_code(runner, project, capfd):
    result = invoke(runner, "run", "--", "-c",
                    "import sys; print(sys.argv[1:]); sys.exit(3)", "--x")
    assert result.exit_code == 3
    assert "['--x']" in capfd.readouterr().out


def test_run_named_target(runner, project, capfd):
    result = invoke(runner, "run", "app", "--", "-c", "print('hi')")
    assert result.exit_code == 0
    assert capfd.readouterr().out.splitlines() == ["hi"]


def test_run_unknown_target(runner, project):
    result = invoke(runner, "run", "unit_test")
    assert result.exit_code == 1
    assert "No executable target named 'unit_test'. Choose from: app" in result.output


def test_run_several_apps_needs_a_name(runner, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    write_reply(tmp_path / "build" / "Release",
                [{"name": "a", "path": PYTHON}, {"name": "b", "path": PYTHON}])
    result = invoke(runner, "run")
    assert result.exit_code == 1
    assert "several executables, choose one: a, b" in result.output


def test_run_not_built(runner, tmp_path):
    write_reply(tmp_path / "build" / "Debug",
                [{"name": "app", "path": "bin/app"}])
    result = invoke(runner, "run", "-p", str(tmp_path), "-b", "Debug")
    assert result.exit_code == 1
    assert "'app' has not been built" in result.output


def test_run_no_build(runner, tmp_path):
    result = invoke(runner, "run", "-p", str(tmp_path))
    assert result.exit_code == 1
    assert "Run 'conan build .' first." in result.output


def test_run_no_apps(runner, tmp_path):
    write_reply(tmp_path / "build" / "Release", [])
    result = invoke(runner, "run", "-p", str(tmp_path))
    assert "The build has no executable targets." in result.output


@pytest.mark.skipif(sys.platform == "win32", reason="uses conanrun.sh")
def test_run_uses_conanrun(runner, project, capfd):
    generators = project / "build" / "Release" / "generators"
    generators.mkdir()
    (generators / "conanrun.sh").write_text("export CTOOLS_FOO=bar\n")
    result = invoke(runner, "run", "app", "-c",
                    "import os; print(os.environ['CTOOLS_FOO'])")
    assert result.exit_code == 0
    assert capfd.readouterr().out.splitlines() == ["bar"]


# ── ctools test ──────────────────────────────────────────────────────────────
def test_test_list(runner, project):
    result = invoke(runner, "test", "--list")
    assert result.output == f"mock_test\t{PYTHON}\nunit_test\t{PYTHON}\n"


def test_test_runs_every_target(runner, project):
    result = invoke(runner, "test", "-c", "pass")
    assert result.exit_code == 0, result.output
    assert "── mock_test ──" in result.output and "── unit_test ──" in result.output
    assert "All 2 test targets passed." in result.output


def test_test_reports_failures(runner, project):
    result = invoke(runner, "test", "-c", "raise SystemExit(1)")
    assert result.exit_code == 1
    assert "Failed: mock_test, unit_test" in result.output


def test_test_one_target(runner, project, capfd):
    result = invoke(runner, "test", "unit_test", "-c", "print('ran')")
    assert result.exit_code == 0
    assert capfd.readouterr().out.splitlines() == ["ran"]
    assert "──" not in result.output


def test_test_no_tests(runner, tmp_path):
    write_reply(tmp_path / "build" / "Release",
                [{"name": "app", "path": PYTHON}])
    result = invoke(runner, "test", "-p", str(tmp_path))
    assert "The build has no test targets." in result.output
