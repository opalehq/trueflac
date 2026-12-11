---
title: Releasing
description: How a version of trueflac is released to GitHub and PyPI.
---

Releases are made by [semantic-release](https://semantic-release.gitbook.io/) when `develop` is
merged into `main`. Nothing is published by hand.

## What decides the version

The commits since the last release:

| Commits | Version |
| --- | --- |
| a `fix:` or `perf:` | patch: 0.1.0 → 0.1.1 |
| a `feat:` | minor: 0.1.0 → 0.2.0 |
| a `BREAKING CHANGE:` footer | major, or minor while the version is 0.x |

A breaking change needs the `BREAKING CHANGE:` footer: the commit analyzer reads it, not the `!`
after the type. Write both, as commitlint expects the `!` too.

## The 0.x versions

trueflac starts at 0.1.0: the API may still change before 1.0. Two settings make it so:

- the tag `v0.0.0` on the first commit, so that the first release counts from zero (semantic-release
  starts at 1.0.0 otherwise);
- a release rule in `.releaserc.json` that makes a breaking change a **minor** release.

Going to 1.0 is a decision: remove that rule, and the next breaking change, or a commit with a
`BREAKING CHANGE:` footer saying so, releases 1.0.0.

`docs:`, `test:`, `ci:`, `build:`, `chore:` and `refactor:` commits make no release on their own.

## What the release workflow does

`.github/workflows/release.yml` runs on each push to `main`:

1. **Wait for CI**: the release waits until the checks of the commit have passed.
2. **Create Release**: semantic-release computes the version, writes it into `pyproject.toml` and
   `uv.lock` (`scripts/bump_version.py`), adds the notes to `CHANGELOG.md`, commits them as
   `chore(release): X.Y.Z`, tags `vX.Y.Z` and publishes the GitHub release.
3. **Publish to PyPI**: from the tag, `uv build` makes the wheel and the source archive, published
   by [trusted publishing](https://docs.pypi.org/trusted-publishers/): PyPI trusts this workflow
   in the `pypi` environment, and no token is stored.
4. **Sync develop**: `main` is merged back into `develop`.
5. **Opale website**: the journal of [opalehq.dev](https://opalehq.dev) lists the releases of the
   family as GitHub gives them when it is built. Once the version is on PyPI, the workflow calls its
   Vercel deploy hook, kept in the `OPALE_SITE_DEPLOY_HOOK` organisation secret; without it, or if
   the call fails, the release goes on and the journal shows the version at its next build.

The documentation workflow then publishes this site from `main`, so the docs always match the
released version.

## When GitHub has no macOS runner

GitHub sometimes has no macOS machine free: the macOS tests wait, then are cancelled after about
15 minutes, and the release stops at **Wait for CI** without publishing anything.

The maintainer's Mac can then run them as a [self-hosted
runner](https://docs.github.com/en/actions/hosting-your-own-runners), labelled `trueflac-mac`
and started only for that run:

1. Start the runner on the Mac (`./run.sh` in its folder).
2. Run the CI by hand on `main`, with the macOS tests on that Mac:
   `gh workflow run ci.yml --ref main -f macos_runner=trueflac-mac`. The checks keep their
   names, so they replace the cancelled ones on the same commit.
3. Once they pass, rerun the release: `gh run rerun <release run id>`. Then stop the runner.

The runner is only used by this manual run, never by pull requests: a fork must not run code on
that Mac. The repository also asks for approval before running the workflows of any outside
contributor.

## After a release

Edit the GitHub release: a short summary on top, in plain words, then the generated notes.
