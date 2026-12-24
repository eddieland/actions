"""Tests of `check-wiki/check_wiki.py`. Run them with `python3 -m unittest discover tests`."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "check-wiki"))

from check_wiki import Wiki, _printable

GOOD = {
    "docs/wiki/Home.md": "See [[Two Words]], [[the end|Two Words#the-end-of-a_b]] and [below](#below).\n\n## Below\n",
    "docs/wiki/Two-Words.md": "\n".join(
        [
            "[code](https://github.com/me/it/blob/main/src/a.py) and [all](https://github.com/me/it)",
            "[a heading](https://github.com/me/it/blob/main/README.md#top-1), [away](https://example.com/x)",
            "[lines](https://github.com/me/it/blob/main/README.md?plain=1#L1) is no heading",
            "[here](https://github.com/me/it/wiki/Home#below) [new](https://github.com/me/it/wiki/_new)",
            "[oil](#%C3%B6l) [real](#real) [big](#a-big-snake_case-one_two--x) [closed](#closed)",
            "[brackets](https://github.com/me/it/blob/main/src/(app)/b.py)",
            "## The end, of `a_b`",
            "## \u00d6l",
            "````",
            "```",
            "````",
            "## Real",
            "```",
            "[[In Code]] [x](gone.md)",
            "```",
            "Also `[[In Code]]`.",
            "- ```sh",
            "  [[In Code]]",
            "  ```",
            "> 1. ~~~",
            "> [[In Code]]",
            "> ~~~",
            "```a``` is code",
            "## A _big_ snake_case `one_two` & __x__",
            "## Closed ##",
            "[code in it](#the-foo_bar-option) [quoted](<#closed> 'Title')",
            "## _The `foo_bar` option_",
            "```markdown",
            "> ```",
            "[[In Code]]",
            "```",
        ]
    ),
    "docs/wiki/_Sidebar.md": "- [[Home]]\n- [[Second|Two Words]]\n",
    "README.md": "# Top\n# Top\n[wiki](docs/wiki/Home.md#below), [gone, but not ours](gone.md)\n",
    "src/a.py": "",
    "src/(app)/b.py": "",
}


class WikiTest(unittest.TestCase):
    def problems(self, changes: dict[str, str | None]) -> list[str]:
        """What the check says about the good wiki with these files changed, or taken away."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, text in {**GOOD, **changes}.items():
                if text is not None:
                    (root / name).parent.mkdir(parents=True, exist_ok=True)
                    (root / name).write_text(text, encoding="utf-8")
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)
            return Wiki(root, Path("docs/wiki"), "me/it").problems()

    def test_a_good_wiki(self) -> None:
        self.assertEqual(self.problems({}), [])

    def test_wrong_links_on_a_page(self) -> None:
        text = "\n".join(
            [
                "[[Nowhere]] [[Home]] [[x|Home#nope]]",
                "[up](#nope)",
                "~~~",
                "```",
                "~~~",
                "[file](../a.md)",
                "[gone](https://github.com/me/it/blob/main/src/b.py)",
                "[no heading](https://github.com/me/it/blob/main/README.md#nope)",
                "![picture](a.png)",
                "[ref]: https://github.com/me/it/tree/main/lib",
                "[with a query](https://github.com/me/it/blob/main/gone.md?plain=1)",
                "[by its address](https://github.com/me/it/wiki/Gone)",
            ]
        )
        page, files = "docs/wiki/Two-Words.md", "a wiki has no files beside it. Write [[Text|Page Name]], or the whole "
        self.assertEqual(
            self.problems({page: text, "docs/wiki/Home.md": "## Below\n"}),
            [
                f"{page}:1: [[Nowhere]]: no such page",
                f"{page}:1: [[Home#nope]]: no such heading",
                f"{page}:2: (#nope): no such heading",
                f"{page}:6: (../a.md): {files}address of a file on GitHub",
                f"{page}:7: (https://github.com/me/it/blob/main/src/b.py): no such file",
                f"{page}:8: (https://github.com/me/it/blob/main/README.md#nope): no such heading",
                f"{page}:9: (a.png): {files}address of a file on GitHub",
                f"{page}:11: (https://github.com/me/it/blob/main/gone.md?plain=1): no such file",
                f"{page}:12: (https://github.com/me/it/wiki/Gone): no such file",
                f"{page}:10: (https://github.com/me/it/tree/main/lib): no such file",
            ],
        )

    def test_a_page_that_the_sidebar_does_not_list(self) -> None:
        self.assertEqual(
            self.problems({"docs/wiki/_Sidebar.md": "[[Home]]"}),
            ["docs/wiki/Two-Words.md: _Sidebar.md does not link to it"],
        )

    def test_a_file_that_is_no_page(self) -> None:
        self.assertEqual(
            self.problems({"docs/wiki/more/notes.md": "", "docs/wiki/a.csv": ""}),
            [
                f"docs/wiki/{name}: not a page. Everything in this folder is published, so keep it elsewhere"
                for name in ("a.csv", "more/notes.md")
            ],
        )

    def test_a_link_into_the_wiki_from_elsewhere(self) -> None:
        text = "\n".join(
            [
                "[a](docs/wiki/Gone.md) [b](docs/wiki/Home.md#nope) [c](docs/wiki/Home.md) [d](/docs/wiki/Gone.md)",
                "[e](https://github.com/me/it/wiki/Gone) [f](https://github.com/me/it/blob/main/docs/wiki/Gone.md)",
                "[g](https://github.com/me/it/wiki) [not ours](https://github.com/me/it/blob/main/gone.md)",
            ]
        )
        self.assertEqual(
            self.problems({"README.md": "# Top\n# Top\n" + text}),
            [
                "README.md:3: (docs/wiki/Gone.md): no such file",
                "README.md:3: (docs/wiki/Home.md#nope): no such heading",
                "README.md:3: (/docs/wiki/Gone.md): no such file",
                "README.md:4: (https://github.com/me/it/wiki/Gone): no such file",
                "README.md:4: (https://github.com/me/it/blob/main/docs/wiki/Gone.md): no such file",
            ],
        )

    def test_a_code_block_that_never_ends(self) -> None:
        self.assertEqual(
            self.problems({"docs/wiki/Home.md": "## Below\n- ```\n  a\n[[Nowhere]]\n"}),
            ["docs/wiki/Home.md:2: this code block never ends, so nothing after it was checked"],
        )

    def test_other_ways_to_write_a_link(self) -> None:
        self.assertEqual(
            self.problems({"docs/wiki/Home.md": "## Below\n[a](#x 'Title') [b](<#y z>) [c](#w \"Title\")\n"}),
            [f"docs/wiki/Home.md:2: ({link}): no such heading" for link in ("#x", "#y z", "#w")],
        )

    def test_what_follows_a_code_block_is_checked(self) -> None:
        for block in ("- ```sh\n  a\n  ```\n", "```a``` is code\n\n\n"):
            self.assertEqual(
                self.problems({"docs/wiki/Home.md": f"## Below\n{block}[[Nowhere]]"}),
                ["docs/wiki/Home.md:5: [[Nowhere]]: no such page"],
            )

    def test_odd_files(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, text in {**GOOD, "bad.md": ""}.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text, encoding="utf-8")
            (root / "bad.md").write_bytes(
                b"\xff [a](docs/wiki/Gone.md) [b](docs/wiki/%00.md) [c](docs/wiki/" + b"x" * 5000 + b")"
            )
            (root / "docs/wiki/Folder.md").mkdir()
            (root / "docs/wiki/Link.md").symlink_to("/etc/hostname")
            (root / "docs/wiki/Broken.md").symlink_to("nowhere")
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "add", "bad.md"], cwd=root, check=True)
            found = Wiki(root, Path("docs/wiki"), "me/it").problems()
        self.assertEqual([line.split(": ")[0] for line in found[:2]], ["docs/wiki/Broken.md", "docs/wiki/Link.md"])
        self.assertEqual([line[:9] for line in found[2:]], ["bad.md:1:"] * 3)

    def test_no_text_takes_long(self) -> None:
        many = 100_000
        for text in (
            "[",
            "[[a",
            "\\[",
            "[a](",
            "[a](x",
            '[a](x "',
            "`",
            "# _a",
            "# [a](",
            "\n# a",
            "\n[a](#a)\n",
            "[a](<x",
            "[a](x '",
            "> ",
        ):
            with self.subTest(text):
                start = time.monotonic()
                self.problems(
                    {"README.md": text * many, "docs/wiki/Two-Words.md": "## The end of `a_b`\n" + text * many}
                )
                self.assertLess(time.monotonic() - start, 5)

    def test_what_is_printed_is_no_command_to_the_runner(self) -> None:
        self.assertEqual(_printable("a\n::warning::b ##[add-mask]c \udcff"), "a?: :warning: :b ## [add-mask]c \\udcff")

    def test_a_folder_without_a_front_page(self) -> None:
        self.assertEqual(self.problems({"docs/wiki/Home.md": None}), ["docs/wiki: needs Home.md and _Sidebar.md"])


if __name__ == "__main__":
    unittest.main()
