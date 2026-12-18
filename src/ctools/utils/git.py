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


# ── Functions ────────────────────────────────────────────────────────────────
def _git(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False
    )

def init_git_repo(dest_dir: Path, project_name: str) -> None:
    """
    Initializes a git repository in 'dest_dir' and commits the generated
    files, mirroring the commit the "Create Project" workflow makes.
    Problems are reported as warnings since the project itself was created.
    """
    if shutil.which("git") is None:
        click.secho(
            "Warning: git not found, skipping repository setup.",
            fg="yellow",
            err=True
        )
        return

    for args in (
        ("init", "--quiet"),
        ("add", "-A"),
        ("commit", "--quiet", "-m", f"Create {project_name}")
    ):
        result = _git(*args, cwd=dest_dir)
        if result.returncode != 0:
            click.secho(
                f"Warning: 'git {' '.join(args)}' failed: "
                f"{(result.stderr or result.stdout).strip()}",
                fg="yellow",
                err=True
            )
            return

