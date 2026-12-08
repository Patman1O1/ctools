# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from pathlib import Path
import getpass
import subprocess
import sys

# Pip Imports
import click

# Local Imports
from mkproj import languages
from mkproj.language import Language
from mkproj.project import Project


# ── Constants ────────────────────────────────────────────────────────────────
PROJECT_TYPES: dict[str, str] = {
    "executable": "Executable",
    "static": "Static Library",
    "shared": "Shared Library",
    "interface": "Interface Library",
}


# ── Functions ────────────────────────────────────────────────────────────────
def default_author() -> str:
    """Returns git's user.name, falling back to the login name."""
    try:
        result = subprocess.run(["git", "config", "user.name"],
                                capture_output=True, text=True, check=False)
        if result.stdout.strip():
            return result.stdout.strip()
    except OSError:
        pass
    return getpass.getuser()


def create_project(language: Language,
                   name: str,
                   project_type: str,
                   author: str | None,
                   namespace: str,
                   version: str,
                   description: str,
                   output: Path | None) -> None:
    try:
        project: Project = Project(name,
                                   language,
                                   PROJECT_TYPES[project_type],
                                   author or default_author(),
                                   namespace,
                                   version,
                                   description)
        dest_dir: Path = (output or Path.cwd() / name).resolve()
        project.render(dest_dir, languages.CMAKE.version)
    except (ValueError, OSError) as e:
        raise click.ClickException(str(e)) from e

    click.echo(f"Created {language} {project.type.lower()} "
               f"'{project.name}' in {dest_dir}")


def project_options(func):
    """Options shared by every language subcommand."""
    decorators = [
        click.argument("name"),
        click.option("-t", "--type", "project_type",
                     type=click.Choice(list(PROJECT_TYPES)),
                     default="executable", show_default=True,
                     help="The kind of project to generate."),
        click.option("-a", "--author", default=None,
                     help="Project author. Defaults to git's user.name."),
        click.option("-n", "--namespace", default="",
                     help="CMake target namespace and include directory. "
                          "Defaults to the project name."),
        click.option("-v", "--version", "version", default="0.1.0",
                     show_default=True, help="Initial project version."),
        click.option("-d", "--description", default="",
                     help="Short project description."),
        click.option("-o", "--output", default=None,
                     type=click.Path(file_okay=False, path_type=Path),
                     help="Directory to create. Defaults to ./NAME."),
    ]
    for decorator in reversed(decorators):
        func = decorator(func)
    return func


# ── Commands ─────────────────────────────────────────────────────────────────
@click.group()
@click.version_option(package_name="mkproj")
def main() -> None:
    """Generate C and C++ projects with CMake and Conan."""


@main.command("c")
@project_options
def c(**kwargs) -> None:
    """Create a C project called NAME."""
    create_project(languages.C, **kwargs)


@main.command("cpp")
@project_options
def cpp(**kwargs) -> None:
    """Create a C++ project called NAME."""
    create_project(languages.CPP, **kwargs)


if __name__ == "__main__":
    sys.exit(main())
