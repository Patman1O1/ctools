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

Every project also gets a `conan-center/` folder holding a recipe in the
layout [conan-center-index](https://github.com/conan-io/conan-center-index)
expects (`recipes/NAME/config.yml`, `all/conanfile.py`, `all/conandata.yml`
and `all/test_package/`). It downloads a released source archive instead of
packaging the working tree, uses the standard `shared`/`fPIC` options and never
builds tests. `conan-center/README.md` lists what to fill in (release URL,
sha256, homepage, topics) before copying the recipe into a fork of
conan-center-index.

## `ctools run` and `ctools test`

Run the executables that `conan build .` built in a project made by
`ctools create`. `ctools run` runs a normal executable target, and
`ctools test` runs the Google Test targets.

```sh
ctools run [OPTIONS] [TARGET] [ARGS]...
ctools test [OPTIONS] [TARGET] [ARGS]...
```

| Option | Description |
| --- | --- |
| `-p, --project-dir DIRECTORY` | The project's root directory. Defaults to `.`. |
| `-b, --build-type TEXT` | Build type to use, such as `Release` or `Debug`. Defaults to the most recently configured one. |
| `--list` | List the targets and their paths instead of running them. |

`TARGET` can be left out of `ctools run` when the project has one executable.
`ctools test` runs every test target when `TARGET` is left out, and exits
with a non-zero status if any of them fails. `ARGS` are passed to each
program, with an optional `--` in front of them:

```sh
conan build . -s build_type=Debug
ctools run my-app -- --verbose
ctools test --gtest_filter='Parser.*'
```

The targets come from the CMake file API reply that the generated
`CMakeLists.txt` asks for with `cmake_file_api()`, in
`build/<build type>/.cmake/api/v1/reply/` (or `build/` for multi-config
generators). An executable that links `gtest` or `gmock` is a test target.
Programs run in the environment from Conan's `generators/conanrun.sh` (or
`conanrun.bat`), so shared libraries from Conan packages are found.

## `ctools ctest`

Runs the tests that a project made by `ctools create` registers with CTest,
in the build that `conan build .` made. Every Google Test case is its own
CTest test, so CTest's filtering, parallel runs and reports all work.

```sh
ctools ctest [OPTIONS] [ARGS]...
```

| Option | Description |
| --- | --- |
| `-p, --project-dir DIRECTORY` | The project's root directory. Defaults to `.`. |
| `-b, --build-type TEXT` | Build type to use, such as `Release` or `Debug`. Defaults to the most recently configured one. |

`ARGS` are passed to `ctest`, with an optional `--` in front of them. Failed
tests always print their output, and the command exits with ctest's status:

```sh
conan build . -s build_type=Debug
ctools ctest -- -R 'Parser\.' -j 8
```

It uses the `ctest` that belongs to the CMake that configured the build (so
the CMake from Conan's `tool_requires` works even when it is not on `PATH`),
passes `-C` for multi-config generators, and runs in Conan's `conanrun`
environment like `ctools run`.

Generated projects call `enable_testing()` in the top-level `CMakeLists.txt`
when `BUILD_TESTS` is on, so plain `ctest --test-dir build/Debug` works as
well. `conan build .` runs the tests with CTest after building whenever the
`build_tests` option is on (it is for `Debug` builds); pass
`-c tools.build:skip_test=True` to skip them.

## Running the tests

Install ctools with its test dependencies, then run `pytest` from the
repository root:

```sh
pip install -e ".[test]"
pytest
```

The suite lives in `tests/`:

| File | What it covers |
| --- | --- |
| `test_format.py` | The snake, screaming and Pascal case helpers. |
| `test_language.py` | The `Language` model and the built-in C, C++ and CMake languages. |
| `test_project.py` | `Project` validation, and the files rendered for every language and project type. |
| `test_cli.py` | `ctools create`: options, prompts, errors and git setup. |
| `test_run.py` | `ctools run`, `ctools test`, `ctools ctest` and the CMake file API reader, using hand-written replies. |
| `test_build.py` | Configures and builds every generated project with CMake, runs a built executable with `ctools run`, and runs the generated Google Test cases with `ctools ctest`. |
| `test_conan_center.py` | Mocks a Conan Center submission: `conan create` on the generated recipe from a throwaway conan-center-index checkout, installing it from that checkout as a remote, and uploading to a local `conan_server`. |

`test_build.py` is slow and needs CMake 4.3 or newer, Ninja, and a compiler
that supports C23 and C++26 (GCC 14 or newer), so it is skipped unless you
ask for it. The `ctools ctest` tests also need Google Test and Google Mock
where CMake's `find_package(GTest)` finds them (`libgtest-dev` and
`libgmock-dev` on Ubuntu), and skip themselves otherwise:

```sh
pip install "cmake>=4.3"
CXX=g++-14 pytest -m build
```

`test_conan_center.py` has the same needs plus Conan 2, and runs offline in a
temporary `CONAN_HOME`. The upload test also needs the `conan_server` command
on `PATH`. Install `conan-server` in its own virtual environment, because it
ships its own copy of Conan's `conans` package:

```sh
pip install -e ".[test,conan]" "cmake>=4.3"
python -m venv ~/.conan-server && ~/.conan-server/bin/pip install conan-server
PATH="$PATH:$HOME/.conan-server/bin" CC=gcc-14 CXX=g++-14 pytest -m conan_center
```

Add `--cov=ctools --cov-report=term-missing` to see which lines are not
tested. GitHub Actions runs all three suites on every push and pull request.
