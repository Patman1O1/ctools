# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from datetime import date
from pathlib import Path
from typing import Final
import shutil

# Pip Imports
from jinja2 import Environment, FileSystemLoader

# Local Imports
from ctools.utils.format import to_pascal_case, to_screaming_case, to_snake_case
from ctools.models.language import Language


# ── Constants ────────────────────────────────────────────────────────────────
TEMPLATES_DIR: Final[Path] = Path(__file__).resolve().parents[1] / "templates"
COMMON_DIR: Final[Path] = TEMPLATES_DIR / "common"



# ── `ProjectTemplate` Definition ─────────────────────────────────────────────
