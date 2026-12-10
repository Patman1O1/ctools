
# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from pathlib import Path
import getpass
import shutil
import subprocess

# Pip Imports
import click

# Local Imports
from ctools.models import languages
from ctools.models.language import Language
from ctools.models.project import Project
from ctools.utils import cmake
from ctools.utils.cmake import BuildError, Target


# ── Constants ────────────────────────────────────────────────────────────────
LANGUAGES: dict[str, Language] = {
    "C": languages.C,
    "C++": languages.CPP,
}

PROJECT_TYPES: dict[str, str] = {
    "executable": "Executable",
    "static": "Static Library",
    "shared": "Shared Library",
    "interface": "Interface Library",
}


# ── Helpers ──────────────────────────────────────────────────────────────────
def _git(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                          text=True, check=False)


def default_author() -> str:
    """Returns git's user.name, falling back to the login name."""
    if shutil.which("git"):
        name: str = _git("config", "user.name", cwd=Path.cwd()).stdout.strip()
        if name:
            return name
    return getpass.getuser()


def load_build(project_dir: Path,
               build_type: str | None) -> tuple[Path, list[Target]]:
    """Finds a project's build directory and its executable targets."""
    try:
        build_dir: Path = cmake.find_build_dir(project_dir.resolve(),
                                               build_type)
        return build_dir, cmake.load_targets(build_dir, build_type)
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


def init_git_repo(dest_dir: Path, project_name: str) -> None:
    """
    Initializes a git repository in 'dest_dir' and commits the generated
    files, mirroring the commit the "Create Project" workflow makes.
    Problems are reported as warnings since the project itself was created.
    """
    if shutil.which("git") is None:
        click.secho("Warning: git not found, skipping repository setup.",
                    fg="yellow", err=True)
        return

    for args in (("init", "--quiet"),
                 ("add", "-A"),
                 ("commit", "--quiet", "-m", f"Create {project_name}")):
        result = _git(*args, cwd=dest_dir)
        if result.returncode != 0:
            click.secho(f"Warning: 'git {' '.join(args)}' failed: "
                        f"{(result.stderr or result.stdout).strip()}",
                        fg="yellow", err=True)
            return


# ── Commands ─────────────────────────────────────────────────────────────────
@click.group()
@click.version_option(package_name="ctools")
def cli() -> None:
    """
    A collection of utility commands for working with C and C++ Projects.
    """
    return


@cli.command("create")
@click.argument("name")
@click.option("-l", "--language", type=click.Choice(list(LANGUAGES),
                                                    case_sensitive=False),
              prompt=True, help="The language the project will be in.")
@click.option("-t", "--type", "project_type",
              type=click.Choice(list(PROJECT_TYPES), case_sensitive=False),
              prompt=True, help="The type of project that will be created.")
@click.option("-a", "--author", default=None,
              help="Project author. Defaults to git's user.name.")
@click.option("-n", "--namespace", default="",
              help="Namespace applied to CMake targets and the directory all "
                   "header files are under. Defaults to the project name.")
@click.option("-v", "--version", "version", default="0.1.0",
              show_default=True, help="Initial project version.")
@click.option("-d", "--description", default="",
              help="Short project description, written to README.md.")
@click.option("-o", "--output", default=None,
              type=click.Path(file_okay=False, path_type=Path),
              help="Directory to create the project in. Defaults to ./NAME.")
@click.option("--git/--no-git", default=True, show_default=True,
              help="Initialize a git repository and commit the project.")
def create(name: str,
           language: str,
           project_type: str,
           author: str | None,
           namespace: str,
           version: str,
           description: str,
           output: Path | None,
           git: bool) -> None:
    """
    Create a C or C++ project called NAME.

    This is the local equivalent of the "Create Project" workflow in
    c-cpp-project-template: it generates the same files into a new directory
    instead of rewriting a repository made from the template.
    """
    # Normalize case-insensitive choices back to their canonical keys.
    language = next(k for k in LANGUAGES if k.lower() == language.lower())
    project_type = project_type.lower()

    dest_dir: Path = (output or Path.cwd() / name).resolve()
    try:
        project: Project = Project(name,
                                   LANGUAGES[language],
                                   PROJECT_TYPES[project_type],
                                   author or default_author(),
                                   namespace,
                                   version,
                                   description)
        project.render(dest_dir, languages.CMAKE.version)
    except (ValueError, OSError) as e:
        raise click.ClickException(str(e)) from e

    if git:
        init_git_repo(dest_dir, project.name)

    click.echo(f"Created {language} {project.type.lower()} "
               f"'{project.name}' in {dest_dir}")


RUN_SETTINGS: dict = {"ignore_unknown_options": True,
                      "allow_interspersed_args": False}


@cli.command("run", context_settings=RUN_SETTINGS)
@build_options
@click.argument("target", required=False)
@click.argument("args", nargs=-1, type=click.UNPROCESSED)
def run(target: str | None,
        args: tuple[str, ...],
        build_type: str | None,
        project_dir: Path,
        list_only: bool) -> None:
    """
    Run an executable TARGET built by Conan, passing it ARGS.

    TARGET can be left out when the project builds one executable. Targets
    that link Google Test are left out; use 'ctools test' for those.
    """
    target, args = split_target(target, args)
    build_dir, targets = load_build(project_dir, build_type)
    apps: list[Target] = [t for t in targets if not t.is_test]
    if list_only:
        list_targets(apps)
        return

    chosen: list[Target] = pick_targets(apps, target, "executable")
    if len(chosen) > 1:
        names = ", ".join(t.name for t in chosen)
        raise click.ClickException(f"The build has several executables, "
                                   f"choose one: {names}")
    app: Target = chosen[0]
    check_built(app)
    try:
        env = cmake.run_environment(build_dir)
    except BuildError as e:
        raise click.ClickException(str(e)) from e

    result = subprocess.run([str(app.path), *args], env=env, check=False)
    raise SystemExit(result.returncode)


@cli.command("test", context_settings=RUN_SETTINGS)
@build_options
@click.argument("target", required=False)
@click.argument("args", nargs=-1, type=click.UNPROCESSED)
def test(target: str | None,
         args: tuple[str, ...],
         build_type: str | None,
         project_dir: Path,
         list_only: bool) -> None:
    """
    Run the Google Test executables built by Conan, passing each one ARGS.

    Runs every test target, or only TARGET when it is given. Exits with a
    non-zero status when any of them fails.
    """
    target, args = split_target(target, args)
    build_dir, targets = load_build(project_dir, build_type)
    tests: list[Target] = [t for t in targets if t.is_test]
    if list_only:
        list_targets(tests)
        return

    chosen: list[Target] = pick_targets(tests, target, "test")
    for t in chosen:
        check_built(t)
    try:
        env = cmake.run_environment(build_dir)
    except BuildError as e:
        raise click.ClickException(str(e)) from e

    failed: list[str] = []
    for t in chosen:
        if len(chosen) > 1:
            click.secho(f"── {t.name} ──", bold=True)
        if subprocess.run([str(t.path), *args], env=env,
                          check=False).returncode != 0:
            failed.append(t.name)

    if failed:
        raise click.ClickException(f"Failed: {', '.join(failed)}")
    if len(chosen) > 1:
        click.secho(f"All {len(chosen)} test targets passed.", fg="green")


@cli.command("ctest", context_settings=RUN_SETTINGS)
@build_options(with_list=False)
@click.argument("args", nargs=-1, type=click.UNPROCESSED)
def ctest(args: tuple[str, ...],
          build_type: str | None,
          project_dir: Path) -> None:
    """
    Run the tests registered with CTest in a build made by Conan.

    ARGS are passed to ctest, for example '-R Parser' or '-j 8'. Failed
    tests print their output. Exits with ctest's status.
    """
    if args[:1] == ("--",):
        args = args[1:]
    try:
        build_dir: Path = cmake.find_build_dir(project_dir.resolve(),
                                               build_type)
        command: list[str] = [cmake.ctest_command(build_dir),
                              "--test-dir", str(build_dir),
                              "--output-on-failure"]
        config = cmake.ctest_configuration(build_dir, build_type)
        if config:
            command += ["-C", config]
        env = cmake.run_environment(build_dir)
    except BuildError as e:
        raise click.ClickException(str(e)) from e

    result = subprocess.run([*command, *args], env=env, check=False)
    raise SystemExit(result.returncode)
