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

# ── `Project` Definition ─────────────────────────────────────────────────────
class Project(ABC):
    # ── Fields ───────────────────────────────────────────────────────────────
    _name: str
    _namespace: str
    author: str
    description: str
    language: Language
    version: str

    # ── Dunder Methods ───────────────────────────────────────────────────────
    def __init__(self,
                 name: str,
                 language: Language,
                 author: str,
                 namespace: str = "",
                 version: str = "0.1.0",
                 description: str = "") -> None:  # raises ValueError
        self.name = name
        self.language = language
        self.author = author
        self.namespace = namespace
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
    def namespace(self) -> str: return self._namespace

    @property
    def package_name(self) -> str: return to_pascal_case(self._name)

    @property
    @abstractmethod
    def type(self) -> str: pass

    # ── Setters ──────────────────────────────────────────────────────────────
    @name.setter
    def name(self, name: str) -> None:
        if name == "":
          raise ValueError("\"name\" cannot be empty")
        self._name = to_snake_case(name)

    @namespace.setter
    def namespace(self, namespace: str) -> None:
        if namespace != "":
            self._namespace = to_snake_case(namespace)
        else:
            self._namespace = self.name

    # ── Methods ──────────────────────────────────────────────────────────────
    def render_path(self, path: Path) -> Path:
        context: dict[str, object] = {
            "project": self,
            "language": self.language
        }

        # Interpolate {{ }} in every path segment
        parts: list[str] = [
            self.environment.from_string(part).render(**context)
            for part in path.parts
        ]
        return Path(*parts)

    def copy_files(self, dst: Path) -> None:
        common: Path = self.root/"common"
        for path in common.iterdir():
            shutil.copyfile(path, dst)

    @abstractmethod
    def render_files(self) -> None: pass
