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
class Project:
    # ── Fields ───────────────────────────────────────────────────────────────
    name: str
    package_name: str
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

        self.package_name = to_pascal_case(name)
        self.language = language
        self.type = type
        self.author = author
        self.namespace = to_snake_case(namespace) if namespace else self.name
        self.version = version
        self.description = description

    # ── Methods ──────────────────────────────────────────────────────────────
    @staticmethod
    def _create_env(search_path: Path) -> Environment:
        env: Environment = Environment(
            loader=FileSystemLoader(search_path),
            keep_trailing_newline=True,
            trim_blocks=True,
            lstrip_blocks=True,
        )

        env.filters["to_screaming_case"] = to_screaming_case
        env.filters["to_pascal_case"] = to_pascal_case

        return env

    def _render_tree(self,
                     template_dir: Path,
                     dest_dir: Path,
                     context: dict[str, object],
                     skip: set[str] | frozenset[str] = frozenset()) -> None:
        """
        Renders every file under 'template_dir' into 'dest_dir'. Files ending
        in '.j2' are rendered with Jinja (path segments included) and have the
        suffix dropped; all other files are copied as-is.
        """
        env: Environment = Project._create_env(template_dir)

        for path in sorted(template_dir.rglob("*")):
            if not path.is_file():
                continue

            rel: Path = path.relative_to(template_dir)
            if rel.parts[0] in skip or rel.as_posix() in skip:
                continue

            # Interpolate {{ }} in every path segment, then drop the .j2 suffix
            parts: list[str] = [env.from_string(p).render(**context)
                                for p in rel.parts]
            dest: Path = dest_dir.joinpath(*parts)
            dest.parent.mkdir(parents=True, exist_ok=True)

            if path.suffix == ".j2":
                dest = dest.with_name(dest.name.removesuffix(".j2"))
                template = env.get_template(rel.as_posix())
                dest.write_text(template.render(**context), encoding="utf-8")
            else:
                shutil.copyfile(path, dest)

    def render(self, dest_dir: Path, cmake_version: str) -> None:
        """
        Generates the project in 'dest_dir', which must not exist or must be
        empty.
        """
        if dest_dir.exists() and (not dest_dir.is_dir()
                                  or any(dest_dir.iterdir())):
            raise FileExistsError(
                f"'{dest_dir}' already exists and is not an empty directory"
            )
        dest_dir.mkdir(parents=True, exist_ok=True)

        context: dict[str, object] = {
            "project": self,
            "language": self.language,
            "cmake_version": cmake_version,
            "year": date.today().year,
        }

        # Sources, CMake and Conan files
        self._render_tree(TEMPLATES_DIR,
                          dest_dir,
                          context,
                          SKIPPED_DIRS.get(self.type, set()) | {COMMON_DIR.name})

        # Files shared by every project (.clang-format, .gitignore, LICENSE, ...)
        self._render_tree(COMMON_DIR, dest_dir, context)

        # Write the project description to the README.md file
        (dest_dir / "README.md").write_text(
            f"# {self.name}\n\n{self.description}\n", encoding="utf-8"
        )
