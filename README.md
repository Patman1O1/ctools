# ctools

Tools for C and C++ projects.

## Installation

```sh
pip install .
```

## `ctools create`

Creates a new C or C++ project with CMake and Conan. It generates the same
files as the "Create Project" workflow in
[c-cpp-project-template](https://github.com/Patman1O1/c-cpp-project-template),
but runs locally and writes the project to a new directory instead of
rewriting a repository made from the template.

```sh
ctools create NAME [OPTIONS]
```

| Option | Description |
| --- | --- |
| `-l, --language [C\|C++]` | The language the project will be in. Prompted for if omitted. |
| `-t, --type [executable\|static\|shared\|interface]` | The type of project. Prompted for if omitted. |
| `-a, --author TEXT` | Project author. Defaults to git's `user.name`. |
| `-n, --namespace TEXT` | Namespace for CMake targets and the header directory. Defaults to the project name. |
| `-v, --version TEXT` | Initial project version. Defaults to `0.1.0`. |
| `-d, --description TEXT` | Short description, written to `README.md` and `CMakeLists.txt`. |
| `-o, --output DIRECTORY` | Directory to create. Defaults to `./NAME`. Must not exist or be empty. |
| `--git / --no-git` | Run `git init` and commit the files as `Create NAME`. On by default. |

Example:

```sh
ctools create my-lib -l C++ -t shared -d "A shared library"
```
