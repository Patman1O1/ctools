# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from typing import Final

# Local Imports
from mkproj.language import Language


# ── Languages ────────────────────────────────────────────────────────────────
C: Final[Language] = Language("C", hdr_ext=".h", src_ext=".c", std=23,
                              template_dir="c")
CPP: Final[Language] = Language("C++", hdr_ext=".hpp", src_ext=".cpp", std=26,
                                template_dir="c++")
CMAKE: Final[Language] = Language("CMake", ext=".cmake", version="4.3.0")
