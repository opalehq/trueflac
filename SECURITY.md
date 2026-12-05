# Security

## Reporting a vulnerability

Do not disclose a vulnerability in an issue. Use **GitHub private reporting**: the repository's
*Security* tab › *Report a vulnerability*. Describe the problem, its impact and, if possible, how to
reproduce it. You will get an answer within a week.

## Supported versions

Only the latest released version receives security fixes.

## What trueflac does with your files

- It only **reads** them: it never writes, moves, renames or deletes a file, and never changes a tag.
- It never goes on the network and sends nothing anywhere.
- Audio is decoded by [libsndfile](https://libsndfile.github.io/libsndfile/) through
  [soundfile](https://github.com/bastibe/python-soundfile). A file it cannot read gives an
  `unreadable` verdict, not a crash.
