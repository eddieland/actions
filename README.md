# actions

What the repositories of [eddieland](https://github.com/eddieland) share in GitHub Actions. Anyone may use it ([MIT](LICENSE)), but it is made for these repositories, and it can change.

## A wiki from docs/wiki

The pages of a repository's GitHub wiki lie in its folder `docs/wiki`. A pull request changes them beside the code that they describe, and a merge to `main` publishes them.

| | What it does | Rights |
| --- | --- | --- |
| [`publish-wiki.yml`](.github/workflows/publish-wiki.yml), a workflow to call | Replaces the wiki's pages with the folder. A page that left the folder leaves the wiki | `contents: write`, for this one job |
| [`check-wiki`](check-wiki/action.yml), a step in a job that runs anyway | Every link to a page, a heading or a file of the repository leads there, and the sidebar lists every page | None |

### Checklist for a repository

1. **Turn the wiki on** in the repository's settings. If a configuration manages the settings, turn it on there: `has_wiki: true`. A private repository needs a paid plan for a wiki.
2. **Save a first page by hand.** GitHub makes the wiki's own repository only then. Open `https://github.com/OWNER/NAME/wiki/_new` and press **Save page**, with any text. The first publishing replaces it.
3. **Write two pages,** in the pull request that steps 4 to 6 belong to: `docs/wiki/Home.md`, which says in its first lines whom the wiki is for, and `docs/wiki/_Sidebar.md`, which links to every page. Begin with one subject that is hard to get right, not with an empty page for each. In the folder:
   - A page is linked as `[[Page Name]]` or `[[Text|Page Name#heading]]`. Its file is the name with hyphens, `Page-Name.md`.
   - A file of the repository is linked by its whole address, `https://github.com/OWNER/NAME/blob/main/…`. A wiki has no files beside it. Link to a file and not to a line of `main`, since lines move and the check does not see that.
   - Everything in the folder is published, so only pages lie there.
4. **Publish.** Add `.github/workflows/wiki.yml`:

   ```yaml
   name: Wiki
   on:
     push:
       branches: [main]
       paths: [docs/wiki/**]
     workflow_dispatch:
   permissions: {}
   jobs:
     publish:
       permissions:
         contents: write
       uses: eddieland/actions/.github/workflows/publish-wiki.yml@<commit>
   ```

5. **Check.** Add one step, after the checkout, to a job that runs on every pull request, also if only Markdown changed:

   ```yaml
   - uses: eddieland/actions/check-wiki@<commit>
   ```

6. **Write down how the wiki stays true,** as a section of `AGENTS.md`: a change is not finished until its page says the same as the code, in the same pull request, and nobody edits the wiki on GitHub. With a table: what changes, and which page follows. Write each page there as a relative link, such as `[Home](docs/wiki/Home.md)`, and the check notices when it moves. Nothing else keeps a page true.
7. **Merge.** That publishes the pages.

If step 2 was forgotten, the workflow publishes nothing, ends well, and a warning says what to click. After that, press **Run workflow** on `https://github.com/OWNER/NAME/actions/workflows/wiki.yml`.

- **A wiki that has pages already loses each one that is not in the folder.** So bring them over first: clone `https://github.com/OWNER/NAME.wiki.git`, copy its pages into `docs/wiki`, and compare the two with `diff -r` before you merge.
- **To see what a branch would change,** once `wiki.yml` is on the default branch, press **Run workflow** and choose the branch. From any branch but the default one it publishes nothing and shows the difference.
- **The default branch has to be called `main`.** The example and the check both say so.
- **If the repository allows only chosen actions,** `eddieland/actions` has to be one of them.

### Run the check on your machine

From the root of the repository, with the commit that it pins:

```bash
curl -fsSL https://raw.githubusercontent.com/eddieland/actions/<commit>/check-wiki/check_wiki.py | python3 - docs/wiki
```

### The pin

`<commit>` is the full commit of `main` here. Never write a branch: then a change here would run in your repository with a right to write before anybody has read it. And write no `# main` behind the commit: [zizmor](https://docs.zizmor.sh/audits/#ref-version-mismatch) reads that as a promise that the commit is the newest one of `main`, and fails as soon as it is not.

```bash
git ls-remote https://github.com/eddieland/actions main
```

**To move it forward,** let Dependabot do it. It counts the two places as two dependencies, so give it a group, and both come in one pull request:

```yaml
version: 2
updates:
  - package-ecosystem: github-actions
    directory: /
    schedule:
      interval: monthly
    groups:
      actions:
        patterns: ["*"]
```

Without Dependabot, put in the commit that the command above prints. Read what changed first: `https://github.com/eddieland/actions/compare/OLD...NEW`. There is no hurry: an old pin goes on working, and the two may differ for a while.

### What it is safe for

- **It gets the calling repository's own token and nothing else.** It asks for no secret.
- **It never publishes for a pull request,** also not one from a fork: the job runs only on a push and by hand, whatever the caller writes under `on:`.
- **It publishes only the default branch,** and always its newest commit.
- **The check needs no token,** opens no address, and runs nothing from the repository that it checks. What it prints about a file cannot pass for a command to GitHub's runner. So it is safe on a pull request from a fork.
- **The actions that it uses are pinned to a commit.**
- **Whoever can merge to `main` can change the wiki.** A public repository's wiki is public.

### Minutes

The publishing runs only if `docs/wiki` changed, for some seconds, which GitHub counts as one minute. The check is a step of about a second.

## Work on it

[`AGENTS.md`](AGENTS.md) has the rules, and the [wiki](docs/wiki/Home.md) says how it works inside.

```bash
python3 -m unittest discover tests
```
