"""Check the wiki's source folder: every link leads somewhere, and the sidebar lists every page.

    python3 check_wiki.py docs/wiki

Run it from the root of the repository that has the wiki. It needs git and nothing outside the standard library. It
reads files and opens no address. It checks:

- every file in the folder is a page: all of them are published
- `[[Page Name]]`, `[[Text|Page Name]]` and `[[Text|Page Name#heading]]` name a page, and a heading on it
- `[text](#heading)` names a heading on the same page
- a link to this repository on GitHub, on `main`, names a file or folder in it, and a heading if it is Markdown
- a link to this repository's wiki on GitHub names a page and a heading
- `_Sidebar.md` links to every page
- a link into the folder or the wiki, from Markdown elsewhere in the repository, names a page and a heading

Links to anywhere else are counted and not opened. A link is `[text](address)` or `[name]: address`: HTML, a bare
address and the link around a picture are not seen.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from bisect import bisect_left
from pathlib import Path
from urllib.parse import unquote

# A pull request may come from anybody, so no pattern here may take long on any text: each stops at the next bracket.
_PAGE_LINK = re.compile(r"\[\[([^\[\]|\n]+)(?:\|([^\[\]\n]+))?\]\]")
_LINK = re.compile(
    r"\[(?:[^\[\]\\]|\\.){0,300}\]"
    r"\(\s*(?:<([^<>\n]*)>|((?:[^()\s<>]|\([^()\s<>]*\))+))(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)"
)
_REFERENCE = re.compile(r"^ {0,3}\[[^\]\n]+\]:[ \t]*<?([^\s>]+)>?", re.MULTILINE)


class Wiki:
    """The pages of one folder, in one repository."""

    def __init__(self, root: Path, folder: Path, repository: str) -> None:
        self.root = root.resolve()
        self.folder = self.root / folder
        address = rf"https://github\.com/{re.escape(repository)}"
        self.files_here = re.compile(rf"{address}/(?:blob|tree|raw)/main(?:/(.*))?", re.IGNORECASE)
        #: `/wiki/_new` and the like are no pages.
        self.wiki_here = re.compile(rf"{address}/wiki(?:/([^/_][^/]*)?)?", re.IGNORECASE)
        self.pages = {file.stem: file for file in sorted(self.folder.glob("*.md")) if _is_file(file)}
        self._anchors: dict[Path, set[str]] = {}
        #: Links to other places, which nobody opened.
        self.elsewhere = 0

    def problems(self) -> list[str]:
        """What is wrong, one line for each, with file and line."""
        if self.folder.resolve() != self.folder:
            return [f"{self._name(self.folder)}: a symbolic link, and not a folder"]
        if "Home" not in self.pages or "_Sidebar" not in self.pages:
            return [f"{self._name(self.folder)}: needs Home.md and _Sidebar.md"]
        found = [
            f"{self._name(file)}: not a page. Everything in this folder is published, so keep it elsewhere"
            for file in sorted(self.folder.rglob("*"))
            if (file.is_symlink() or file.is_file()) and file not in self.pages.values()
        ]
        for file in self.pages.values():
            found += self._page(file)
        listed = {_page_of(link)[0] for _, link in _page_links(_prose(self.pages["_Sidebar"])[0])}
        found += [
            f"{self._name(file)}: _Sidebar.md does not link to it"
            for name, file in self.pages.items()
            if not name.startswith("_") and name not in listed
        ]
        for file in self._other_markdown():
            found += self._into_the_wiki(file)
        return found

    def _page(self, file: Path) -> list[str]:
        text, never_closed = _prose(file)
        found = []
        if never_closed:
            found.append(
                f"{self._name(file)}:{never_closed}: this code block never ends, so nothing after it was checked"
            )
        for line, link in _page_links(text):
            name, heading = _page_of(link)
            if name not in self.pages:
                found.append(f"{self._name(file)}:{line}: [[{link}]]: no such page")
            elif heading and unquote(heading) not in self._headings(self.pages[name]):
                found.append(f"{self._name(file)}:{line}: [[{link}]]: no such heading")
        for line, link in _links(text):
            wrong = self._wrong_on_a_page(file, link)
            if wrong:
                found.append(f"{self._name(file)}:{line}: ({link}): {wrong}")
        return found

    def _wrong_on_a_page(self, file: Path, link: str) -> str | None:
        path, heading = _split(link)
        if not path:
            return None if unquote(heading) in self._headings(file) else "no such heading"
        if not re.match(r"[a-z][a-z0-9+.-]*:", link, re.IGNORECASE):
            return "a wiki has no files beside it. Write [[Text|Page Name]], or the whole address of a file on GitHub"
        target = self._ours(path)
        if target is None:
            self.elsewhere += 1
            return None
        return self._wrong_at(target, heading)

    def _ours(self, address: str) -> Path | None:
        """The file or folder that an address on GitHub shows, if it is of this repository's `main` or its wiki."""
        if file := self.files_here.fullmatch(address):
            return self.root / unquote(file[1] or "")
        if page := self.wiki_here.fullmatch(address):
            return self.folder / f"{unquote(page[1] or 'Home')}.md"
        return None

    def _into_the_wiki(self, file: Path) -> list[str]:
        found = []
        for line, link in _links(_prose(file)[0]):
            path, heading = _split(link)
            if not path:
                continue
            target: Path | None
            if re.match(r"[a-z][a-z0-9+.-]*:", link, re.IGNORECASE):
                target = self._ours(path)
            else:
                start = self.root if path.startswith("/") else file.parent
                target = start / unquote(path).lstrip("/")
            target = target and Path(os.path.normpath(target))
            if target and (target == self.folder or self.folder in target.parents):
                wrong = self._wrong_at(target, heading)
                if wrong:
                    found.append(f"{self._name(file)}:{line}: ({link}): {wrong}")
        return found

    def _other_markdown(self) -> list[Path]:
        listed = subprocess.run(
            ["git", "ls-files", "-z", "*.md"], cwd=self.root, check=True, capture_output=True
        ).stdout
        files = [self.root / os.fsdecode(name) for name in listed.split(b"\0") if name]
        return [file for file in files if _is_file(file) and self.folder not in file.parents]

    def _wrong_at(self, target: Path, heading: str) -> str | None:
        try:
            if not target.exists():
                return "no such file"
        except (OSError, ValueError):  # Too long for a path, or with a zero byte
            return "no such file"
        if heading and target.suffix == ".md" and target.is_file() and unquote(heading) not in self._headings(target):
            return "no such heading"
        return None

    def _headings(self, file: Path) -> set[str]:
        if file not in self._anchors:
            self._anchors[file] = _anchors(file)
        return self._anchors[file]

    def _name(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()


def _is_file(file: Path) -> bool:
    return file.is_file() and not file.is_symlink()


def _split(link: str) -> tuple[str, str]:
    """An address without its `?query`, and the heading. `?plain=1#L3` is a line of the file and no heading."""
    address, _, heading = link.partition("#")
    path, _, query = address.partition("?")
    return path, "" if query.startswith("plain=") else heading


def _page_of(link: str) -> tuple[str, str]:
    """The name of a page's file, and the heading, of `Page Name#heading`."""
    name, _, heading = link.partition("#")
    return name.strip().replace(" ", "-"), heading


#: The first line of a code block, also in a list or a quotation. A line such as "```a``` is code" is none.
_FENCE = re.compile(r"(?:[ \t>]|[-*+][ \t]|\d{1,9}[.)][ \t])*(`{3,}(?=[^`]*$)|~{3,})")


def _unfenced(file: Path) -> tuple[list[str], int]:
    """The lines, with those of code blocks left empty. And the line of a block that never ends, or 0."""
    lines: list[str] = []
    fence, start, quoted = "", 0, False
    for number, line in enumerate(file.read_text(encoding="utf-8-sig", errors="replace").split("\n"), 1):
        if fence:
            end = line.strip(" \t\r>" if quoted else " \t\r")
            if end.startswith(fence) and not end.strip(fence[0]):
                fence = ""
            line = ""
        elif mark := _FENCE.match(line):
            fence, start, quoted, line = mark[1], number, ">" in mark[0], ""
        lines.append(line)
    return lines, start if fence else 0


def _prose(file: Path) -> tuple[str, int]:
    """The text with code blanked out, so that lines keep their numbers. And the line of a block that never ends, or 0."""
    code = re.compile(r"(?<!`)(`+)(?!`)[^`\n]*(?<!`)\1(?!`)")
    lines, never_closed = _unfenced(file)
    return code.sub(lambda found: " " * len(found[0]), "\n".join(lines)), never_closed


def _page_links(text: str) -> list[tuple[int, str]]:
    return _with_lines(text, [(link.start(), (link[2] or link[1]).strip()) for link in _PAGE_LINK.finditer(text)])


def _links(text: str) -> list[tuple[int, str]]:
    found = [(link.start(), link[1] or link[2] or "") for link in _LINK.finditer(text)]
    return _with_lines(text, found + [(link.start(), link[1]) for link in _REFERENCE.finditer(text)])


def _with_lines(text: str, found: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Each link with its line in place of its position."""
    ends = [end.start() for end in re.finditer("\n", text)]
    return [(bisect_left(ends, at) + 1, link) for at, link in found]


_CODE = "\u3400"
#: `_text_`, and `__text__`. Underscores within a word are no emphasis.
_EMPHASIS = re.compile(r"(?<![\w\\])(_{1,3})(?![\s_])((?:[^_]|(?<=\w)_(?=\w))+?)(?<!\s)\1(?!\w)")


def _anchors(file: Path) -> set[str]:
    """The anchors that GitHub gives the headings of a file, after "Section links" in its documentation."""
    found: set[str] = set()
    counts: dict[str, int] = {}
    for line in _unfenced(file)[0]:
        heading = re.match(r" {0,3}#{1,6}(?=\s)(.*)", line)
        if not heading:
            continue
        text = heading[1].strip()
        bare = text.rstrip("#")
        if not bare or bare[-1].isspace():
            text = bare.strip()
        # Code keeps its underscores, so a letter stands for it while the others are taken away.
        code = re.findall(r"`+[^`]*`+", text)
        text = _EMPHASIS.sub(r"\2", re.sub(r"`+[^`]*`+", _CODE, text))
        parts = iter(code)
        text = re.sub(_CODE, lambda _: next(parts, _CODE), text)
        text = re.sub(r"\[([^\[\]]*)\]\([^()\s]*\)", r"\1", text).lower()
        anchor = first = re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", text))
        while anchor in found:
            counts[first] = counts.get(first, 0) + 1
            anchor = f"{first}-{counts[first]}"
        found.add(anchor)
    return found


def _repository() -> str:
    """`owner/name`, from GitHub Actions or from the address of `origin`."""
    given = os.environ.get("GITHUB_REPOSITORY")
    if given:
        return given
    address = subprocess.run(["git", "remote", "get-url", "origin"], check=True, capture_output=True, text=True).stdout
    return "/".join(re.split(r"[/:]", address.strip().removesuffix(".git"))[-2:])


def _printable(text: str) -> str:
    """The text on one line and without a command to GitHub's runner, which reads what a step prints."""
    text = text.encode("utf-8", "backslashreplace").decode()
    text = re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", "?", text)
    return text.replace("::", ": :").replace("##[", "## [")


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python3 check_wiki.py FOLDER", file=sys.stderr)
        return 2
    wiki = Wiki(Path.cwd(), Path(sys.argv[1]), _repository())
    problems = wiki.problems()
    for problem in problems:
        print(_printable(problem))
    print(f"{len(wiki.pages)} files, {len(problems)} problems. {wiki.elsewhere} links to other places were not opened.")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
