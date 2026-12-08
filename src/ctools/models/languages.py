# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from typing import Final

# Local Imports
from ctools.models.language import Language


# ── Languages ────────────────────────────────────────────────────────────────
C: Final[Language] = Language("C", hdr_ext=".h", src_ext=".c", std=23)
CPP: Final[Language] = Language("C++", hdr_ext=".hpp", src_ext=".cpp", std=26)
CMAKE: Final[Language] = Language("CMake", ext=".cmake", version="4.3.0")
