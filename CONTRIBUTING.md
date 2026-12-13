# Contributing to trueflac

Thanks for your interest! Issues and pull requests are welcome.

## Before coding

- **A wrong verdict**: open an issue with the "Bug" template and the output of
  `trueflac check --json <file>`. Say how you know where the file comes from. Please do not attach
  copyrighted music.
- **A new check or format**: open an issue first to discuss it, with the paper, the specification or
  the encoder it relies on.
- **A security flaw**: never in a public issue, see [SECURITY.md](SECURITY.md).

## Setting up

[uv](https://docs.astral.sh/uv/) installs Python 3.13 and the development tools from `uv.lock`:

```sh
uv sync
uv run pytest
uv run ruff check src tests bench scripts
uv run ruff format --check src tests bench scripts
uv run mypy src
```

The checks also run before each commit with [pre-commit](https://pre-commit.com/):
`uvx pre-commit install --hook-type pre-commit --hook-type commit-msg`.

## The bench

Any change to the detection is measured on the bench, before and after:

```sh
uv run bench/build.py   # once: rebuilds ~4 GB of clips, needs ffmpeg and oggenc
uv run bench/score.py
```

It rebuilds genuine clips from public recordings and the same clips encoded and decoded back
(see [bench/README.md](bench/README.md)). Put both scores in the pull request.

## The documentation

The site [opalehq.github.io/trueflac](https://opalehq.github.io/trueflac/) is built from `docs/` with
[Kiln](https://github.com/Laidwin/kiln). To preview it (Docker needed):

```sh
uvx --from 'griffe>=1.14,<2' griffe dump trueflac --search src --docstyle google --full --output api.json
docker run --rm -it -p 4321:4321 -v "$PWD":/project ghcr.io/laidwin/kiln:v1 serve
```

## Project rules

- **No false accusation.** A genuine file flagged as suspect is a bug, and it weighs more than a
  missed fake. A new check must keep every `genuine*` group of the bench at zero.
- **"Suspect", never "fake".** trueflac reports clues; it never claims a file is fake.
- **Data, not sentences.** The library returns a `Verdict` that applications word in their own
  language; only `describe()` and the command line hold English text.
- **Read only.** trueflac never writes, moves or deletes a file and never goes on the network.
- **Two dependencies.** numpy and soundfile, nothing else at run time; ask before adding one.
- **Everything in English**: code, comments, docs, tests.
- **Tests**: every check has a test on synthetic audio (`tests/`); no audio file in the repository.
- **Documentation**: a visible change updates the README and the pages of `docs/` in the same pull
  request; the public API keeps Google-style docstrings, which make its reference.

## Pull requests

One PR = one topic, on its own branch from `develop`. Describe what changes and how you checked it (the
template asks for a **Summary** and a **Testing** list). Commit messages follow
[Conventional Commits](https://www.conventionalcommits.org/) with a scope from a closed list:
`detector`, `cli`, `bench`, `deps`, `release`, `merge` (`feat(detector): …`, `fix(cli): …`,
`docs: …`). The subject is at most 72 characters and body lines at most 100; every pull request is
checked against [.commitlintrc.json](.commitlintrc.json).

## How the project is run

Who reviews and merges, how a version is planned and how to become a member of the organisation:
[GOVERNANCE.md](https://github.com/opalehq/.github/blob/main/GOVERNANCE.md). Everyone follows the
[Code of Conduct](https://github.com/opalehq/.github/blob/main/CODE_OF_CONDUCT.md).

By contributing, you agree that your code is published under the MIT license.
