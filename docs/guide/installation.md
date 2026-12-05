---
title: Installation
description: Install trueflac with pip or uv.
---

trueflac needs **Python 3.11 or later**. It depends on numpy and
[soundfile](https://github.com/bastibe/python-soundfile), whose wheels ship
[libsndfile](https://libsndfile.github.io/libsndfile/) on Linux, macOS and Windows: there is
nothing else to install.

## As a library

```sh
pip install trueflac
```

Or, in a project managed with [uv](https://docs.astral.sh/uv/):

```sh
uv add trueflac
```

## As a command only

uv installs the command in an environment of its own:

```sh
uv tool install trueflac
trueflac --version
```

To run it once without installing it:

```sh
uvx trueflac check ~/Music/Album/
```

## From the source

```sh
git clone https://github.com/opalehq/trueflac.git
cd trueflac
uv sync
uv run trueflac --version
```

[Development](/contribute/development/) explains the rest of the setup.
