# ── Imports ──────────────────────────────────────────────────────────────────
# Builtin Imports
from abc import ABC, abstractmethod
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

PROJECT_TYPES: Final[tuple[str, ...]] = (
    "Executable",
    "Static Library",
    "Shared Library",
    "Interface Library",
)

# Template paths (top-level directories, or full paths relative to the
# templates directory) that a project type does not use.
SKIPPED_DIRS: Final[dict[str, set[str]]] = {
    "Executable": {
        "include",
        "test_package",
        "conan-center/recipes/{{ project.name }}/all/test_package/CMakeLists.txt.j2",
        "conan-center/recipes/{{ project.name }}/all/test_package/test_package{{ language.src_ext }}.j2",
    },
    "Interface Library": {"src"},
}


# ── `Project` Definition ─────────────────────────────────────────────────────
class Project(ABC):
    # ── Fields ───────────────────────────────────────────────────────────────
    _name: str
    language: Language
    type: str
    author: str
    namespace: str
    version: str
    description: str

    # ── Dunder Methods ───────────────────────────────────────────────────────
    def __init__(self,
                 name: str,
                 language: Language,
                 type: str,
                 author: str,
                 namespace: str = "",
                 version: str = "0.1.0",
                 description: str = "") -> None:  # raises ValueError
        if type not in PROJECT_TYPES:
            raise ValueError(f"Unknown project type {type!r}")

        self.name = to_snake_case(name)
        if not self.name:
            raise ValueError(f"Invalid project name {name!r}")

        self.language = language
        self.type = type
        self.author = author
        self.namespace = to_snake_case(namespace) if namespace else self.name
        self.version = version
        self.description = description

    # ── Properties ───────────────────────────────────────────────────────────
    @property
    def root(self) -> Path:
        return Path(__file__).resolve().parents[1]/"templates"

    @property
    def environment(self) -> Environment:
        environment: Environment = Environment(
            loader=FileSystemLoader(self.root),
            keep_trailing_newline=True,
            trim_blocks=True,
            lstrip_blocks=True,
        )

        environment.filters["to_screaming_case"] = to_screaming_case
        environment.filters["to_pascal_case"] = to_pascal_case

        return environment

    @property
    def name(self) -> str: return self._name

    @property
    def package_name(self) -> str: return to_pascal_case(self._name)

    # ── Setters ──────────────────────────────────────────────────────────────
    @name.setter
    def name(self, value: str) -> None: self._name = to_snake_case(value)

    # ── Methods ──────────────────────────────────────────────────────────────
    @abstractmethod
    def render(self) -> None:
        raise NotImplementedError("Cannot call an abstract method")
