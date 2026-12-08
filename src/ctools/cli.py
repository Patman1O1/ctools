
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
