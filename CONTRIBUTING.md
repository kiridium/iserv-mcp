# Contributing

`main` is production. A commit on `main` is ready to release.

## Make a change

1. Branch from `main`. Use `feature/<name>` or `fix/<name>`.
2. Open a pull request into `main`.
3. Merge after the checks pass.

There is no long-lived `develop` branch. A second integration branch needs a second review and can drift away from production. This repository has no staging environment that would use that branch.

## Release

Tag `main` when you publish a version, for example `v0.1.0`.
