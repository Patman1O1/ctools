import pytest

from ctools.models import languages
from ctools.models.language import Language


def test_keyword_arguments_become_attributes():
    lang = Language("Rust", "extra", ext=".rs", std=2024)
    assert lang.name == "Rust"
    assert lang.args == ("extra",)
    assert lang.ext == ".rs"
    assert lang.std == 2024


def test_missing_attribute_raises_attribute_error():
    with pytest.raises(AttributeError, match="no attribute 'hdr_ext'"):
        Language("Rust").hdr_ext


def test_str_is_name():
    assert str(languages.CPP) == "C++"


def test_equality_compares_all_attributes():
    assert Language("C", std=23) == Language("C", std=23)
    assert Language("C", std=23) != Language("C", std=17)
    assert Language("C") != "C"


@pytest.mark.parametrize(("lang", "hdr", "src"), [
    (languages.C, ".h", ".c"),
    (languages.CPP, ".hpp", ".cpp"),
])
def test_builtin_languages(lang, hdr, src):
    assert lang.hdr_ext == hdr
    assert lang.src_ext == src
    assert isinstance(lang.std, int)


def test_cmake_version_is_semver():
    parts = languages.CMAKE.version.split(".")
    assert len(parts) == 3 and all(p.isdigit() for p in parts)
