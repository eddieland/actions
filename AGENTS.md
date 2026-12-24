# Rules for work on actions

What several repositories share in GitHub Actions. Each of them runs the code here, one of them with a right to write, so a mistake reaches all of them.

- **This repository is public.** No names of private repositories, nothing from their pages or logs, no secrets: not in a file, a commit, a pull request or an example. Write `OWNER/NAME`.
- **Only what two repositories need.** What one needs stays there.
- Work on a branch and open a draft pull request. A fresh reviewer, one that did not write it, reads the diff, and its findings are settled before it merges. Pull requests are squash-merged, and the title becomes the commit: a short imperative that a person can read.
- **Rights:** a workflow starts with `permissions: {}`, and each job asks for what it needs, with the reason beside it. Nothing with a right to write runs on a pull request.
- **Other actions are pinned to a commit,** with the version in a comment.
- Values from outside come into a script through `env`, never as `${{ … }}` in its text.
- A change that a caller has to follow is told in the pull request's text: callers read the comparison of two commits when they raise their pin.
- `python3 -m unittest discover tests` runs in seconds. It needs git and rsync. A bug fix comes with a test.

## The wiki: keep it true

`docs/wiki` is the source of this repository's own wiki, for those who change it. How to use it is in `README.md`, and no page repeats that.

| If you change | Then read, and correct |
| --- | --- |
| `publish-wiki.yml` | [Publishing](docs/wiki/Publishing.md), and "What it is safe for" in `README.md` |
| `check-wiki/` | [Checking](docs/wiki/Checking.md) |
