# Checking

[`check_wiki.py`](https://github.com/eddieland/actions/blob/main/check-wiki/check_wiki.py) reads the folder and every other Markdown file that git knows. It needs Python and git, and nothing to install.

## What it promises

- Each link to a page, a heading or a file of the same repository leads there.
- `_Sidebar.md` lists each page.
- Links into the folder or the wiki, from other Markdown files, work.
- Nothing lies in the folder that is not a page.

## What it does not look at

- **Links to other places.** It counts them and opens none. So it never fails because another site is down, and it needs no network.
- **HTML, bare addresses, and the link around a picture.** It sees `[text](address)` and `[name]: address`. The text may hold no brackets of its own and at most 300 characters.
- **Headings that are underlined, or that hold HTML.** A link to one is reported although it works. Write the heading with `#`.
- **What is no prose:** links in HTML comments and in code that is only indented are checked as if they were. Put code between fences.
- **A code block that its list or quotation ends,** or that begins on the line of a checkbox. It is reported as one that never ends.
- **A sidebar that links by whole addresses.** Write `[[Page Name]]` there, or the page counts as not listed.
- **Whether a line number in a link still fits,** and whether a page is true.

## Two traps

- **A pipe in a table.** `[[Text|Page Name]]` inside a table row ends the cell at the pipe. The check does not notice. Write `[[Page Name]]` there.
- **Headings are compared as GitHub writes their anchors,** after ["Section links"](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#section-links): small letters, no punctuation, hyphens for spaces, no `_emphasis_`, and `-1` after the second one of the same name.

## What a stranger can send

It runs on pull requests from anybody, so:

- **No text takes long.** Each pattern stops at the next bracket and lines are counted once. Half a megabyte takes about a second (`test_no_text_takes_long`).
- **Nothing that it prints is a command** to GitHub's runner, which reads what a step prints (`_printable`).
- **It runs nothing from the repository.** `python3 -I` keeps a file there, such as a planted `re.py`, from being loaded.
