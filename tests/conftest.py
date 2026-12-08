# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from pathlib import Path

# Pip Imports
import pytest
from click.testing import CliRunner

# Local Imports
from ctools.models import languages
from ctools.models.language import Language
from ctools.models.project import Project


# ── Fixtures ─────────────────────────────────────────────────────────────────
@pytest.fixture
def runner() -> CliRunner:
    """A Click test runner for invoking `ctools` commands in-process."""
    return CliRunner()


@pytest.fixture
def make_project():
    """Factory that builds a `Project` with sensible defaults."""
    def _make(name: str = "my-lib",
              language: Language = languages.CPP,
              type: str = "Static Library",
              author: str = "Test Author",
              **kwargs) -> Project:
        return Project(name, language, type, author, **kwargs)
    return _make


@pytest.fixture
def render(tmp_path: Path, make_project):
    """Renders a project into a fresh directory and returns that directory."""
    def _render(**kwargs) -> Path:
        dest: Path = tmp_path / "out"
        make_project(**kwargs).render(dest, languages.CMAKE.version)
        return dest
    return _render


def files_in(root: Path) -> set[str]:
    """Every file under 'root', as POSIX paths relative to it."""
    return {p.relative_to(root).as_posix()
            for p in root.rglob("*") if p.is_file()}
