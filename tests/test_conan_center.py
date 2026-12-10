"""
Mocks submitting a generated project to Conan Center, end to end and offline.

Each test turns a generated project into a "release" (a source tarball with
its sha256), drops the generated recipe into a throwaway conan-center-index
checkout, and then does what Conan Center would:

* `conan create recipes/NAME/all --version V`, which is what the
  conan-center-index CI runs on a pull request (build plus test_package).
* Serves that checkout as a `local-recipes-index` remote, which reads
  `config.yml` and `conandata.yml` exactly like ConanCenter does, and
  installs the package from it as a consumer would.
* Uploads the built package to a local `conan_server` and installs the
  binary back from it (needs the `conan_server` command from the
  `conan-server` package).

Everything runs in a temporary CONAN_HOME with no network access. These are
slow and need Conan 2, CMake and compilers new enough for the configured
standards, so they only run with `pytest -m conan_center`.
"""
# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from collections.abc import Callable, Iterator
from pathlib import Path
import hashlib
import os
import re
import shutil
import socket
import subprocess
import tarfile
import time

# Pip Imports
import pytest

# Local Imports
from ctools.models import languages
from ctools.models.project import PROJECT_TYPES


pytestmark = pytest.mark.conan_center

NAME = "my_lib"
VERSION = "0.1.0"
REF = f"{NAME}/{VERSION}"


def _cmake_version() -> str | None:
    if shutil.which("cmake") is None:
        return None
    out = subprocess.run(["cmake", "--version"], capture_output=True,
                         text=True).stdout
    match = re.search(r"\d+\.\d+\.\d+", out)
    return match.group(0) if match else None


CMAKE_FOUND = _cmake_version()
CMAKE_REQUIRED = languages.CMAKE.version

if shutil.which("conan") is None:
    pytest.skip("needs the conan command (Conan 2)", allow_module_level=True)

if CMAKE_FOUND is None or tuple(map(int, CMAKE_FOUND.split("."))) \
        < tuple(map(int, CMAKE_REQUIRED.split("."))):
    pytest.skip(f"needs CMake >= {CMAKE_REQUIRED}, found {CMAKE_FOUND}",
                allow_module_level=True)


# ── Helpers ──────────────────────────────────────────────────────────────────
Conan = Callable[..., subprocess.CompletedProcess[str]]


def _release(project: Path, out_dir: Path) -> tuple[str, str]:
    """
    Packs 'project' (without its conan-center/ folder) the way a GitHub
    release archive is laid out, and returns the archive's URL and sha256.
    """
    archive = out_dir / f"{NAME}-{VERSION}.tar.gz"
    root = f"{NAME}-{VERSION}"

    def exclude(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
        parts = Path(info.name).parts
        return None if len(parts) > 1 and parts[1] == "conan-center" else info

    with tarfile.open(archive, "w:gz") as tar:
        tar.add(project, arcname=root, filter=exclude)

    sha256 = hashlib.sha256(archive.read_bytes()).hexdigest()
    return archive.resolve().as_uri(), sha256


def _make_index(project: Path, index: Path, url: str, sha256: str) -> Path:
    """
    Copies the generated recipe into a conan-center-index style checkout and
    points its conandata.yml at the release. Returns the checkout.
    """
    shutil.copytree(project / "conan-center" / "recipes", index / "recipes")
    conandata = index / "recipes" / NAME / "all" / "conandata.yml"
    text = conandata.read_text(encoding="utf-8")
    text = re.sub(r'url: ".*"', f'url: "{url}"', text)
    text = re.sub(r'sha256: ".*"', f'sha256: "{sha256}"', text)
    conandata.write_text(text, encoding="utf-8")
    return index


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_port(port: int, timeout: float = 20.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return
        except OSError:
            time.sleep(0.2)
    raise TimeoutError(f"conan_server did not listen on port {port}")


# ── Fixtures ─────────────────────────────────────────────────────────────────
@pytest.fixture
def conan(tmp_path: Path) -> Conan:
    """
    Runs `conan` in an isolated CONAN_HOME with no remotes, a detected
    profile, and the installed CMake standing in for the cmake tool_requires.
    """
    home = tmp_path / "conan_home"
    env = {**os.environ, "CONAN_HOME": str(home)}

    def run(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(["conan", *args], capture_output=True,
                                text=True, env=env)
        if check:
            assert result.returncode == 0, \
                f"conan {' '.join(args)}\n{result.stdout}\n{result.stderr}"
        return result

    run("profile", "detect")
    run("remote", "remove", "*", check=False)
    (home / "profiles" / "ci").write_text(
        f"[platform_tool_requires]\ncmake/{CMAKE_FOUND}\n", encoding="utf-8"
    )
    return run


@pytest.fixture
def make_index(tmp_path: Path, render) -> Callable[..., Path]:
    """Renders a project, releases it and returns a conan-center-index copy."""
    def _make(**kwargs) -> Path:
        project = render(**kwargs)
        url, sha256 = _release(project, tmp_path)
        return _make_index(project, tmp_path / "conan-center-index",
                           url, sha256)
    return _make


def _profile_args(lang) -> list[str]:
    args = ["-pr:a", "default", "-pr:a", "ci"]
    if lang == languages.CPP:
        args += ["-s:a", f"compiler.cppstd={lang.std}"]
    return args


def _skip_if_unsupported(result: subprocess.CompletedProcess[str]) -> None:
    """Skips when the local compiler is too old for the template's standard."""
    if "is not supported by" in result.stderr:
        pytest.skip(result.stderr.strip().splitlines()[-1])


# ── Tests ────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("lang", [languages.C, languages.CPP], ids=str)
@pytest.mark.parametrize("type", PROJECT_TYPES)
def test_conan_create_like_cci(conan: Conan, make_index, type, lang):
    """The recipe builds and its test_package passes, as CCI's CI checks."""
    index = make_index(type=type, language=lang, version=VERSION)
    result = conan("create", str(index / "recipes" / NAME / "all"),
                   "--version", VERSION, "--build=missing",
                   *_profile_args(lang), check=False)
    _skip_if_unsupported(result)
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"{REF} (test package)" in result.stdout + result.stderr


@pytest.mark.parametrize("type", PROJECT_TYPES)
def test_install_from_recipes_index(conan: Conan, make_index, type):
    """A consumer can install the package from a CCI-layout remote."""
    lang = languages.C
    index = make_index(type=type, language=lang, version=VERSION)
    conan("remote", "add", "fake-conan-center", str(index),
          "--type=local-recipes-index")

    listed = conan("list", f"{NAME}/*", "-r", "fake-conan-center")
    assert REF in listed.stdout

    result = conan("install", f"--requires={REF}", "--build=missing",
                   "-r", "fake-conan-center", *_profile_args(lang),
                   check=False)
    _skip_if_unsupported(result)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.fixture
def conan_server(tmp_path: Path) -> Iterator[str]:
    """Starts a throwaway conan_server and yields its URL."""
    if shutil.which("conan_server") is None:
        pytest.skip("needs the conan_server command (pip install conan-server)")

    port = _free_port()
    server_dir = tmp_path / "conan_server"
    server_dir.mkdir()
    (server_dir / "server.conf").write_text(
        "[server]\n"
        "jwt_secret: test-secret\n"
        "jwt_expire_minutes: 120\n"
        "ssl_enabled: False\n"
        f"port: {port}\n"
        "public_port:\n"
        "host_name: localhost\n"
        "authorize_timeout: 1800\n"
        "disk_storage_path: ./data\n"
        "disk_authorize_timeout: 1800\n"
        "updown_secret: test-updown\n"
        "\n[write_permissions]\n*/*@*/*: demo\n"
        "\n[read_permissions]\n*/*@*/*: *\n"
        "\n[users]\ndemo: demo\n",
        encoding="utf-8",
    )
    log = (tmp_path / "conan_server.log").open("w")
    proc = subprocess.Popen(["conan_server", "-d", str(server_dir)],
                            stdout=log, stderr=subprocess.STDOUT)
    try:
        _wait_for_port(port)
        yield f"http://localhost:{port}"
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        log.close()


def test_upload_to_local_server(conan: Conan, make_index, conan_server):
    """The package uploads like a published release, and its binary installs."""
    lang = languages.C
    index = make_index(type="Static Library", language=lang, version=VERSION)
    profile = _profile_args(lang)

    conan("create", str(index / "recipes" / NAME / "all"),
          "--version", VERSION, "--build=missing", *profile)

    conan("remote", "add", "local", conan_server)
    conan("remote", "login", "local", "demo", "-p", "demo")
    conan("upload", REF, "-r", "local", "--confirm")

    # Drop the local copy, then get it back without building anything
    conan("remove", f"{NAME}/*", "--confirm")
    # --build=never fails unless the binary comes from the server
    conan("install", f"--requires={REF}", "-r", "local", "--build=never",
          *profile)
    assert REF in conan("list", f"{REF}:*").stdout
