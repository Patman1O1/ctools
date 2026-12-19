# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final
import json
import os
import shutil
import subprocess
import sys

# Pip Imports
import click

# ── Constants ────────────────────────────────────────────────────────────────
# Build types in the order they are tried when none is given.
BUILD_TYPES: Final[tuple[str, ...]] = (
    "Release",
    "Debug",
    "RelWithDebInfo",
    "MinSizeRel",
)

# Where the CMake file API writes its replies, relative to a build directory.
REPLY_DIR: Final[Path] = Path(".cmake") / "api" / "v1" / "reply"

# Libraries that mark an executable as a Google Test target.
TEST_LIBRARIES: Final[tuple[str, ...]] = ("gtest", "gmock")


# ── Errors ───────────────────────────────────────────────────────────────────
class BuildError(Exception):
    """Raised when a build directory or its targets cannot be used."""


# ── `Target` Definition ──────────────────────────────────────────────────────
@dataclass(frozen=True)
class Target:
    """An executable target that CMake generated."""
    name: str
    path: Path
    is_test: bool

    @property
    def is_built(self) -> bool:
        return self.path.is_file()


# ── Helpers ──────────────────────────────────────────────────────────────────
def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise BuildError(f"Could not read '{path}': {e}") from e


def _latest_index(build_dir: Path) -> Path | None:
    """The newest file API index in 'build_dir', if CMake wrote one."""
    # Index names embed a timestamp, so the last one sorted is the newest.
    indexes = sorted((build_dir / REPLY_DIR).glob("index-*.json"))
    return indexes[-1] if indexes else None


def _links_test_library(target: dict[str, Any]) -> bool:
    """Whether a target links Google Test or Google Mock."""
    fragments = [f.get("fragment", "")
                 for f in target.get("link", {}).get("commandFragments", [])]
    dependencies = [d.get("id", "") for d in target.get("dependencies", [])]
    return any(lib in text.lower()
               for text in (*fragments, *dependencies)
               for lib in TEST_LIBRARIES)


# ── Functions ────────────────────────────────────────────────────────────────
def find_build_dir(project_dir: Path,
                   build_type: str | None = None) -> Path:
    """
    Finds the build directory that Conan's cmake_layout made in
    'project_dir': build/<build_type> for single-config generators, or build/
    for multi-config ones. Without a build type, the most recently configured
    one is used.
    """
    build_root: Path = project_dir / "build"
    types = (build_type,) if build_type else BUILD_TYPES
    candidates = [build_root / t for t in types] + [build_root]
    configured = [d for d in candidates if _latest_index(d) is not None]

    if not configured:
        which = f"{build_type} build" if build_type else "CMake build"
        raise BuildError(f"No {which} found in '{build_root}'. "
                         "Run 'conan build .' first.")
    return max(configured, key=lambda d: _latest_index(d).stat().st_mtime)


def load_targets(build_dir: Path,
                 build_type: str | None = None) -> list[Target]:
    """
    Reads the executable targets in 'build_dir' from the CMake file API
    codemodel. 'build_type' picks the configuration of a multi-config build.
    """
    index_path = _latest_index(build_dir)
    if index_path is None:
        raise BuildError(f"'{build_dir}' has no CMake file API reply. "
                         "Run 'conan build .' first.")
    reply_dir: Path = index_path.parent
    index = _read_json(index_path)

    codemodel_file = next((o["jsonFile"] for o in index.get("objects", [])
                           if o.get("kind") == "codemodel"
                           and o.get("version", {}).get("major") == 2), None)
    if codemodel_file is None:
        raise BuildError(f"'{build_dir}' has no CMake codemodel. Make sure "
                         "CMakeLists.txt calls cmake_file_api(QUERY ... "
                         "CODEMODEL 2.3) and run 'conan build .' again.")
    codemodel = _read_json(reply_dir / codemodel_file)

    configurations = codemodel.get("configurations", [])
    if not configurations:
        return []
    configuration = next((c for c in configurations
                          if build_type and c.get("name") == build_type),
                         configurations[0])

    top_build = Path(codemodel.get("paths", {}).get("build", build_dir))
    targets: list[Target] = []
    for entry in configuration.get("targets", []):
        target = _read_json(reply_dir / entry["jsonFile"])
        artifacts = target.get("artifacts", [])
        if target.get("type") != "EXECUTABLE" or not artifacts:
            continue
        path = Path(artifacts[0]["path"])
        targets.append(Target(name=target["name"],
                              path=path if path.is_absolute()
                              else top_build / path,
                              is_test=_links_test_library(target)))
    return sorted(targets, key=lambda t: t.name)


def run_environment(build_dir: Path) -> dict[str, str]:
    """
    The environment to run built programs in. When Conan generated a run
    script (conanrun.sh or conanrun.bat), it is loaded so that shared
    libraries from Conan packages can be found.
    """
    env = dict(os.environ)
    generators: Path = build_dir / "generators"

    # Print the environment as JSON from a shell that sourced the script.
    dump = (f'"{sys.executable}" -c '
            '"import json, os; print(json.dumps(dict(os.environ)))"')
    if sys.platform == "win32":
        script = generators / "conanrun.bat"
        args: list[str] | str = f'call "{script}" >nul && {dump}'
        shell = True
    else:
        script = generators / "conanrun.sh"
        args = ["sh", "-c", f'. "$1" >/dev/null && {dump}', "sh", str(script)]
        shell = False

    if not script.is_file():
        return env

    result = subprocess.run(args, shell=shell, capture_output=True,
                            text=True, check=False)
    try:
        if result.returncode != 0:
            raise ValueError((result.stderr or result.stdout).strip())
        env.update(json.loads(result.stdout.strip().splitlines()[-1]))
    except (ValueError, IndexError) as e:
        raise BuildError(f"Could not load '{script}': {e}") from e
    return env


def read_cache(build_dir: Path) -> dict[str, str]:
    """The entries of 'build_dir'/CMakeCache.txt, without their types."""
    cache: Path = build_dir / "CMakeCache.txt"
    try:
        lines = cache.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    entries: dict[str, str] = {}
    for line in lines:
        if not line or line.startswith(("#", "//")) or "=" not in line:
            continue
        key, value = line.split("=", 1)
        entries[key.split(":", 1)[0]] = value
    return entries


def ctest_command(build_dir: Path) -> str:
    """
    The ctest that belongs to the CMake that configured 'build_dir', so a
    CMake from Conan's tool_requires is used even when it is not on PATH.
    Falls back to the ctest on PATH.
    """
    ctest = read_cache(build_dir).get("CMAKE_CTEST_COMMAND", "")
    if ctest and Path(ctest).is_file():
        return ctest
    found = shutil.which("ctest")
    if found is None:
        raise BuildError("Could not find ctest. Install CMake or add it to "
                         "PATH.")
    return found


def ctest_configuration(build_dir: Path,
                        build_type: str | None = None) -> str | None:
    """
    The configuration to pass to ctest's -C. Only multi-config builds need
    one: 'build_type' when given, otherwise the first configured type.
    """
    types = read_cache(build_dir).get("CMAKE_CONFIGURATION_TYPES", "")
    if not types:
        return None
    return build_type or types.split(";")[0]

def load_build(project_dir: Path,
               build_type: str | None) -> tuple[Path, list[Target]]:
    """Finds a project's build directory and its executable targets."""
    try:
        build_dir: Path = find_build_dir(project_dir.resolve(), build_type)
        return build_dir, load_targets(build_dir, build_type)
    except BuildError as e:
        raise click.ClickException(str(e)) from e


def pick_targets(targets: list[Target], name: str | None,
                 kind: str) -> list[Target]:
    """
    The targets called 'name', or all of 'targets' when no name is given.
    'kind' names the targets in error messages.
    """
    if not targets:
        raise click.ClickException(f"The build has no {kind} targets.")
    if name is None:
        return targets
    chosen = [t for t in targets if t.name == name]
    if not chosen:
        names = ", ".join(t.name for t in targets)
        raise click.ClickException(f"No {kind} target named '{name}'. "
                                   f"Choose from: {names}")
    return chosen


def check_built(target: Target) -> None:
    if not target.is_built:
        raise click.ClickException(f"'{target.name}' has not been built "
                                   f"('{target.path}' is missing). "
                                   "Run 'conan build .' first.")


def split_target(target: str | None,
                 args: tuple[str, ...]) -> tuple[str | None, tuple[str, ...]]:
    """
    Treats a TARGET that looks like an option as the first of ARGS, so that
    'ctools test --gtest_filter=X' runs every test with that filter, and drops
    a '--' that separates TARGET from ARGS.
    """
    if target is not None and target.startswith("-"):
        return None, (target, *args)
    # Drop the '--' in 'ctools run app -- --flag'; Click keeps it after TARGET.
    if args[:1] == ("--",):
        args = args[1:]
    return target, args


def list_targets(targets: list[Target]) -> None:
    for target in targets:
        click.echo(f"{target.name}\t{target.path}")


def build_options(command=None, *, with_list: bool = True):
    """
    Options shared by the commands that use a project's build. Use as
    @build_options, or @build_options(with_list=False) to leave out --list.
    """
    if command is None:
        return lambda c: build_options(c, with_list=with_list)
    command = click.option(
        "-b", "--build-type", default=None,
        help="Build type to use, such as Release or Debug. Defaults to the "
             "most recently configured one.")(command)
    command = click.option(
        "-p", "--project-dir", default=Path("."), show_default=True,
        type=click.Path(file_okay=False, exists=True, path_type=Path),
        help="The project's root directory.")(command)
    if with_list:
        command = click.option(
            "--list", "list_only", is_flag=True,
            help="List the targets instead of running them.")(command)
    return command
