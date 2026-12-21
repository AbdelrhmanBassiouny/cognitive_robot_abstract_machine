# basstler upstream reviews

Kept by basstler. Nothing here is ever merged anywhere.

- **The mirror.** Asking for a fork pull request's upstream review pushes a branch named
  `basstler/upstream-reviews-refresh/<pull request number>`, starting from this one, with a
  `refresh.json`. That push runs `.github/workflows/upstream-reviews-mirror.yml`, which reads the pull request's
  upstream review and keeps it in one comment on the fork pull request, then deletes the
  branch.
- **Requests.** Stack maintenance pushes a branch of its own under `basstler/upstream-reviews-requests/`,
  starting from this one, with a `request.json`. That push runs `.github/workflows/upstream-reviews.yml`, which
  reads the upstream as the request asks and commits `result.json` onto the same branch.
  Each run also deletes the request branches it made, by their `Basstler-request`
  trailer, whose last commit is over an hour old.

Install or update it with `/setup-personal-notes`, which runs
`python -m basstler.setup.steps install-upstream-reviews-action`.
