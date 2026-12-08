import pytest

from ctools.utils.format import to_pascal_case, to_screaming_case, to_snake_case


@pytest.mark.parametrize(("string", "snake", "screaming", "pascal"), [
    ("my-lib", "my_lib", "MY_LIB", "MyLib"),
    ("my_lib", "my_lib", "MY_LIB", "MyLib"),
    ("my lib", "my_lib", "MY_LIB", "MyLib"),
    ("MyLib", "my_lib", "MY_LIB", "MyLib"),
    ("myLib", "my_lib", "MY_LIB", "MyLib"),
    ("HTTPServer", "http_server", "HTTP_SERVER", "HttpServer"),
    ("XMLHttpRequest", "xml_http_request", "XML_HTTP_REQUEST",
     "XmlHttpRequest"),
    ("foo_bar2", "foo_bar_2", "FOO_BAR_2", "FooBar2"),
    ("abc123def", "abc_123_def", "ABC_123_DEF", "Abc123Def"),
    ("lib", "lib", "LIB", "Lib"),
])
def test_case_conversions(string, snake, screaming, pascal):
    assert to_snake_case(string) == snake
    assert to_screaming_case(string) == screaming
    assert to_pascal_case(string) == pascal


@pytest.mark.parametrize("string", ["", "   ", "---", "!!"])
def test_strings_without_words_convert_to_empty(string):
    assert to_snake_case(string) == ""
    assert to_screaming_case(string) == ""
    assert to_pascal_case(string) == ""


@pytest.mark.parametrize("string", ["my-lib", "HTTPServer", "foo_bar2"])
def test_conversions_are_idempotent(string):
    snake = to_snake_case(string)
    assert to_snake_case(snake) == snake
    assert to_snake_case(to_pascal_case(string)) == snake
    assert to_snake_case(to_screaming_case(string)) == snake
