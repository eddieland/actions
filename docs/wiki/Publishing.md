# Publishing

[`publish-wiki.yml`](https://github.com/eddieland/actions/blob/main/.github/workflows/publish-wiki.yml) clones the wiki, which is a git repository of its own, puts the folder in place of its files, and pushes if anything differs. Files are compared by their contents: by size and time, an edit of the same length would be missed when the checkout and the clone fall into one second. The wiki is a mirror: an edit made in GitHub's own editor is gone after the next publishing.

## Why a workflow to call, and not an action

A caller of a workflow needs no runner, no checkout and no steps of its own. The rights, the timeout and the order of the runs stand here once, and the caller cannot leave out the condition that keeps pull requests away.

The script stands in the workflow itself, so that a caller who reads the pinned commit finds all that runs with the right to write in one file. The [tests](https://github.com/eddieland/actions/blob/main/tests/test_publish_wiki.py) cut the script out of the workflow and run it against a wiki on disk.

## What stops it

| | What happens |
| --- | --- |
| Any event but a push or a start by hand | The job is skipped |
| A branch or a tag that is not the default branch | It shows what would change, and publishes nothing |
| `docs/wiki/Home.md` is missing | It fails, since an empty folder would empty the wiki |
| The wiki is off, or has no first page | It ends well, and a warning says what to click |
| Any other failure to reach the wiki, or to ask whether it is on | It fails |

**The weak spot:** GitHub answers "not found" also to a token that may not read the wiki. So a warning about a first page, after pages were published once, means that access is broken.

## Why the first page is made by hand

GitHub makes the repository behind a wiki when somebody saves a first page in the browser. No push and no call to the API does it.

## Two runs at once

They wait for one another (`concurrency`). Of several that wait, GitHub keeps one and does not promise the order. That is no harm: **each run takes the newest commit of its branch,** and not the one that started it. So the last one to run always publishes the newest pages, also when somebody runs an old one again. Runs from another branch have a group of their own, so that a look at the difference never pushes a publishing out of the line.
