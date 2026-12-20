---
title: Development
description: Set up trueflac from source, run the checks and preview these docs.
---

## Setting up

[uv](https://docs.astral.sh/uv/) installs Python 3.13 (pinned in `.python-version`) and the
development tools from `uv.lock`:

```sh
git clone https://github.com/opalehq/trueflac.git
cd trueflac
uv sync
```

The package supports Python 3.11 and later; the CI also runs the tests on 3.11, on macOS and on
Windows.

## Checks

```sh
uv run pytest
uv run ruff check src tests bench scripts
uv run ruff format --check src tests bench scripts
uv run mypy src
```

The same checks, and the commit message rules, run before each commit with
[pre-commit](https://pre-commit.com/). Install the hooks once:

```sh
uvx pre-commit install --hook-type pre-commit --hook-type commit-msg
```

The tests use synthetic audio only: a sine wave cut like an encoder does, a signal built on a
codec grid. No audio file is stored in the repository. A change to the detection is measured on
the [bench](/contribute/bench/) as well.

## Layout

| Path | What it holds |
| --- | --- |
| `src/trueflac/analysis.py` | `analyze()`: the cut highs, then the grids. |
| `src/trueflac/grid.py` | The AAC and Vorbis grid: the MDCT at every start, the contrast, the agreement of two places. |
| `src/trueflac/mp3grid.py` | The MP3 grid: the 576 line shapes rebuilt from the standard. |
| `src/trueflac/resolution.py` | The real resolution: unused low bits, the 16-bit grid, the wall above 22.05 kHz, images. |
| `src/trueflac/verdict.py` | `Verdict`, `Status`, `Clue`, `Cancelled`, `describe()`. |
| `src/trueflac/cli.py` | The `trueflac` command. |
| `bench/` | Builds the bench and scores the detector. |
| `docs/` | This site. |

## Commits

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/):
`type(scope): subject`, the subject at most 72 characters, body lines at most 100. The scope is
optional; when there is one, it comes from a closed list:

| Scope | For |
| --- | --- |
| `detector` | The analysis: cut, grids, verdict. |
| `cli` | The command. |
| `bench` | The bench scripts. |
| `deps` | Dependencies. |
| `release` | Release commits, written by semantic-release. |
| `merge` | Merge commits. |

`feat` makes a minor release, `fix` and `perf` a patch; see [Releasing](/contribute/releasing/).
Every pull request is checked against `.commitlintrc.json`.

## Branches

`develop` holds the work in progress, `main` the released versions. One branch per topic, from
`develop`, merged back into `develop` through a pull request.

A pull request is merged with a merge commit (squash and rebase are off) when its checks pass and
a member other than its author has reviewed it; while the maintainer is the only member, the
maintainer reviews and merges alone. See the
[governance of Opale](https://github.com/opalehq/.github/blob/main/GOVERNANCE.md).

Dependabot opens a pull request each month to update the GitHub Actions of the workflows
(`.github/dependabot.yml`). Its commits are not checked by commitlint.

## Previewing these docs

The site is built with [Kiln](https://github.com/Laidwin/kiln), with Docker. The Python reference is
read from `api.json`, written by [griffe](https://mkdocstrings.github.io/griffe/) from the
docstrings (Google style):

```sh
uvx --from 'griffe>=1.14,<2' griffe dump trueflac --search src --docstyle google --full --output api.json
docker run --rm -it -p 4321:4321 -v "$PWD":/project ghcr.io/laidwin/kiln:v1 serve
```

Then open <http://localhost:4321/>. `site/` and `api.json` are not committed: the docs workflow
builds both on GitHub.
