# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from importlib.metadata import version
from pathlib import Path
import shutil
import subprocess
import sys

# Pip Imports
import pytest

# Local Imports
from ctools import cli as cli_module
from ctools.cli import cli
from ctools.utils import git
from conftest import files_in


requires_git = pytest.mark.skipif(shutil.which("git") is None,
                                  reason="git is not installed")


@pytest.fixture
def git_identity(monkeypatch, tmp_path):
    """Gives git a known identity without touching the user's config."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / ".gitconfig"))
    for key, value in (("user.name", "Git User"),
                       ("user.email", "git@example.com"),
                       ("init.defaultBranch", "main")):
        subprocess.run(["git", "config", "--global", key, value], check=True)


def create(runner, *args, input=None):
    return runner.invoke(cli, ["create", *args], input=input)


# ── Top-level ────────────────────────────────────────────────────────────────
def test_help_lists_create(runner):
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "create" in result.output


def test_version(runner):
    result = runner.invoke(cli, ["--version"])
    assert result.exit_code == 0
    assert version("ctools") in result.output


# ── create ───────────────────────────────────────────────────────────────────
def test_create_with_all_options(runner, tmp_path):
    out = tmp_path / "proj"
    result = create(runner, "My-Lib", "-l", "C++", "-t", "shared",
                    "-a", "Ada", "-n", "acme", "-v", "1.0.0",
                    "-d", "A shared library", "-o", str(out), "--no-git")

    assert result.exit_code == 0, result.output
    assert f"Created C++ shared library 'my_lib' in {out.resolve()}" in result.output
    assert (out / "include" / "acme" / "my_lib.hpp").is_file()
    assert (out / "README.md").read_text() == "# my_lib\n\nA shared library\n"
    conan = (out / "conanfile.py").read_text()
    assert 'author = "Ada"' in conan and 'version = "1.0.0"' in conan
    assert not (out / ".git").exists()


def test_output_defaults_to_cwd_name(runner, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = create(runner, "thing", "-l", "C", "-t", "executable",
                    "-a", "Ada", "--no-git")
    assert result.exit_code == 0, result.output
    assert (tmp_path / "thing" / "src" / "thing.c").is_file()


@pytest.mark.parametrize(("lang", "type"), [
    ("c", "STATIC"), ("c++", "Interface"), ("C", "Shared"),
])
def test_choices_are_case_insensitive(runner, tmp_path, lang, type):
    result = create(runner, "x", "-l", lang, "-t", type, "-a", "A",
                    "-o", str(tmp_path / "x"), "--no-git")
    assert result.exit_code == 0, result.output


def test_prompts_for_language_and_type(runner, tmp_path):
    out = tmp_path / "prompted"
    result = create(runner, "prompted", "-a", "A", "-o", str(out), "--no-git",
                    input="C\nstatic\n")
    assert result.exit_code == 0, result.output
    assert "Language" in result.output and "Project type" in result.output
    assert (out / "src" / "prompted.c").is_file()


@pytest.mark.parametrize(("args", "message"), [
    (["-l", "Rust", "-t", "static"], "Invalid value for '-l'"),
    (["-l", "C", "-t", "plugin"], "Invalid value for '-t'"),
])
def test_invalid_choices_fail(runner, tmp_path, args, message):
    result = create(runner, "x", *args, "-o", str(tmp_path / "x"), "--no-git")
    assert result.exit_code == 2
    assert message in result.output


def test_invalid_name_fails_cleanly(runner, tmp_path):
    result = create(runner, "!!!", "-l", "C", "-t", "static", "-a", "A",
                    "-o", str(tmp_path / "x"), "--no-git")
    assert result.exit_code == 1
    assert "Invalid project name" in result.output


def test_non_empty_output_fails_cleanly(runner, tmp_path):
    out = tmp_path / "taken"
    out.mkdir()
    (out / "keep.txt").write_text("mine")
    result = create(runner, "x", "-l", "C", "-t", "static", "-a", "A",
                    "-o", str(out), "--no-git")
    assert result.exit_code == 1
    assert "already exists" in result.output
    assert files_in(out) == {"keep.txt"}


# ── git integration ──────────────────────────────────────────────────────────
@requires_git
def test_git_repo_is_initialized_and_committed(runner, tmp_path,
                                               git_identity):
    out = tmp_path / "repo"
    result = create(runner, "repo", "-l", "C", "-t", "static", "-a", "A",
                    "-o", str(out))
    assert result.exit_code == 0, result.output

    log = subprocess.run(["git", "log", "--format=%s"], cwd=out,
                         capture_output=True, text=True, check=True)
    assert log.stdout.strip() == "Create repo"
    status = subprocess.run(["git", "status", "--porcelain"], cwd=out,
                            capture_output=True, text=True, check=True)
    assert status.stdout == ""


@requires_git
def test_author_defaults_to_git_user_name(runner, tmp_path, git_identity,
                                          monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = create(runner, "x", "-l", "C", "-t", "static", "--no-git")
    assert result.exit_code == 0, result.output
    assert 'author = "Git User"' in (tmp_path / "x" / "conanfile.py").read_text()


def test_author_falls_back_to_login_without_git(monkeypatch):
    monkeypatch.setattr(cli_module.shutil, "which", lambda _: None)
    monkeypatch.setattr(cli_module.getpass, "getuser", lambda: "login")
    assert cli_module.default_author() == "login"


def test_missing_git_only_warns(runner, tmp_path, monkeypatch):
    monkeypatch.setattr(cli_module.shutil, "which", lambda _: None)
    out = tmp_path / "x"
    result = create(runner, "x", "-l", "C", "-t", "static", "-a", "A",
                    "-o", str(out))
    assert result.exit_code == 0
    assert "git not found" in result.output
    assert not (out / ".git").exists()


def test_failed_git_step_only_warns(runner, tmp_path, monkeypatch):
    def failing_git(*args, cwd):
        return subprocess.CompletedProcess(["git", *args], 1, "", "boom")
    monkeypatch.setattr(cli_module.shutil, "which", lambda _: "/usr/bin/git")
    monkeypatch.setattr(git, "_git", failing_git)
    out = tmp_path / "x"
    result = create(runner, "x", "-l", "C", "-t", "static", "-a", "A",
                    "-o", str(out))
    assert result.exit_code == 0, result.output
    assert "Warning: 'git init --quiet' failed: boom" in result.output
    assert (out / "CMakeLists.txt").is_file()


# ── Entry point ──────────────────────────────────────────────────────────────
def test_module_entry_point_runs():
    result = subprocess.run([sys.executable, "-m", "ctools.main", "--help"],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "create" in result.stdout
