# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from pathlib import Path
import ast

# Pip Imports
import pytest

# Local Imports
from ctools.models import languages
from ctools.models.project import PROJECT_TYPES, TEMPLATES_DIR
from conftest import files_in


COMMON_FILES = {".clang-format", ".clang-tidy", ".clangd", ".gitignore",
                "LICENSE", "README.md", "CMakeLists.txt", "conanfile.py",
                "tests/CMakeLists.txt", "tests/my_lib_test.cpp"}

TEST_PACKAGE_FILES = {"test_package/CMakeLists.txt",
                      "test_package/conanfile.py",
                      "test_package/src/CMakeLists.txt"}


def expected_files(type: str, lang) -> set[str]:
    hdr, src = lang.hdr_ext, lang.src_ext
    files = set(COMMON_FILES)
    if type != "Interface Library":
        files |= {"src/CMakeLists.txt", f"src/my_lib{src}"}
    if type != "Executable":
        files |= {f"include/my_lib/my_lib{hdr}", f"include/my_lib/export{hdr}",
                  f"test_package/src/main{src}"} | TEST_PACKAGE_FILES
    return files


# ── Construction ─────────────────────────────────────────────────────────────
class TestInit:
    def test_name_is_normalized(self, make_project):
        project = make_project(name="My Cool-Lib")
        assert project.name == "my_cool_lib"
        assert project.package_name == "MyCoolLib"

    def test_namespace_defaults_to_name(self, make_project):
        assert make_project(name="MyLib").namespace == "my_lib"

    def test_namespace_is_normalized(self, make_project):
        assert make_project(namespace="AcmeCorp").namespace == "acme_corp"

    def test_defaults(self, make_project):
        project = make_project()
        assert project.version == "0.1.0"
        assert project.description == ""

    def test_unknown_type_raises(self, make_project):
        with pytest.raises(ValueError, match="Unknown project type"):
            make_project(type="Plugin")

    @pytest.mark.parametrize("name", ["", "   ", "---", "!!!"])
    def test_invalid_name_raises(self, make_project, name):
        with pytest.raises(ValueError, match="Invalid project name"):
            make_project(name=name)


# ── Rendering ────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("lang", [languages.C, languages.CPP], ids=str)
@pytest.mark.parametrize("type", PROJECT_TYPES)
class TestRenderEveryCombination:
    def test_generates_expected_files(self, render, type, lang):
        dest = render(type=type, language=lang)
        assert files_in(dest) == expected_files(type, lang)

    def test_no_unrendered_jinja(self, render, type, lang):
        dest = render(type=type, language=lang)
        for path in dest.rglob("*"):
            assert "{{" not in path.name and ".j2" not in path.name
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                for marker in ("{{", "{%", "{#"):
                    assert marker not in text, f"{marker!r} left in {path}"

    def test_conanfiles_are_valid_python(self, render, type, lang):
        dest = render(type=type, language=lang)
        for conanfile in dest.rglob("conanfile.py"):
            ast.parse(conanfile.read_text(encoding="utf-8"),
                      filename=str(conanfile))

    def test_cmake_uses_project_settings(self, render, type, lang):
        dest = render(type=type, language=lang, version="2.3.4")
        cmake = (dest / "CMakeLists.txt").read_text(encoding="utf-8")
        assert f"cmake_minimum_required(VERSION {languages.CMAKE.version})" \
            in cmake
        assert 'project("my_lib"' in cmake
        assert "VERSION 2.3.4" in cmake
        cmake_lang = "C" if lang == languages.C else "CXX"
        assert f"LANGUAGES {cmake_lang}\n" in cmake
        assert f"set(CMAKE_{cmake_lang}_STANDARD {lang.std})" in cmake


class TestRenderContent:
    def test_readme_has_name_and_description(self, render):
        dest = render(description="Does things")
        assert (dest / "README.md").read_text() == "# my_lib\n\nDoes things\n"

    def test_conanfile_metadata(self, render):
        dest = render(author="Ada", version="1.2.3", description="Desc")
        conan = (dest / "conanfile.py").read_text()
        assert "class MyLib(ConanFile):" in conan
        assert 'name = "my_lib"' in conan
        assert 'version = "1.2.3"' in conan
        assert 'author = "Ada"' in conan
        assert 'description = "Desc"' in conan

    def test_namespace_used_for_targets_and_headers(self, render):
        dest = render(namespace="acme")
        assert (dest / "include" / "acme" / "my_lib.hpp").is_file()
        cmake = (dest / "CMakeLists.txt").read_text()
        assert "acme::my_lib_headers" in cmake

    @pytest.mark.parametrize(("type", "shared"), [
        ("Static Library", "OFF"), ("Shared Library", "ON"),
    ])
    def test_build_shared_libs_default(self, render, type, shared):
        cmake = (render(type=type) / "CMakeLists.txt").read_text()
        assert f'option(BUILD_SHARED_LIBS "Build the project as a shared ' \
               f'library" {shared})' in cmake

    def test_common_files_are_copied_verbatim(self, render):
        dest = render()
        common = TEMPLATES_DIR / "common"
        for name in (".clang-format", ".clang-tidy", ".clangd", ".gitignore",
                     "LICENSE"):
            assert (dest / name).read_bytes() == (common / name).read_bytes()


class TestRenderDestination:
    def test_creates_missing_parents(self, tmp_path, make_project):
        dest = tmp_path / "a" / "b" / "c"
        make_project().render(dest, languages.CMAKE.version)
        assert (dest / "CMakeLists.txt").is_file()

    def test_empty_directory_is_allowed(self, tmp_path, make_project):
        dest = tmp_path / "empty"
        dest.mkdir()
        make_project().render(dest, languages.CMAKE.version)
        assert (dest / "CMakeLists.txt").is_file()

    def test_non_empty_directory_is_refused(self, tmp_path, make_project):
        dest = tmp_path / "taken"
        dest.mkdir()
        (dest / "keep.txt").write_text("mine")
        with pytest.raises(FileExistsError):
            make_project().render(dest, languages.CMAKE.version)
        assert files_in(dest) == {"keep.txt"}

    def test_existing_file_is_refused(self, tmp_path, make_project):
        dest = tmp_path / "file"
        dest.write_text("")
        with pytest.raises(FileExistsError):
            make_project().render(dest, languages.CMAKE.version)
