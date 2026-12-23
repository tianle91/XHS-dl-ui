"""Tests for the Apple Notes link-extraction script.

Stdlib only — run from the repository root with::

    PYTHONPATH="$PWD/.backend" .venv/bin/python -m unittest discover tests

``scripts/apple_notes_xhslinks.sh`` reads Apple Notes on a Mac (via AppleScript)
and prints the work links they contain (``xhslink.com`` short links plus
``xiaohongshu.com`` / ``rednote.com`` explore / discovery/item URLs). The
Tests exercise extraction through ``--extract`` and exercise deletion selection
with an ``osascript`` stub. They never access the Notes app.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "apple_notes_xhslinks.sh"


@unittest.skipUnless(shutil.which("bash"), "bash is required to run the script")
class ExtractLinksTest(unittest.TestCase):
    """Exercise ``apple_notes_xhslinks.sh --extract`` as a text filter."""

    def extract(self, text: str) -> list[str]:
        """Run the script's --extract filter over ``text`` and return the links."""
        result = subprocess.run(
            ["bash", str(SCRIPT), "--extract"],
            input=text,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=f"non-zero exit; stderr={result.stderr!r}",
        )
        self.assertEqual(result.stderr, "", msg="--extract must not write to stderr")
        return result.stdout.splitlines()

    def test_plain_text_link(self) -> None:
        self.assertEqual(
            self.extract("check this http://xhslink.com/o/6RRY1UzhcbG out"),
            ["http://xhslink.com/o/6RRY1UzhcbG"],
        )

    def test_link_inside_href_attribute(self) -> None:
        # Note bodies are HTML; the link lives in the href, not the visible text.
        html = '<div><a href="http://xhslink.com/o/6RRY1UzhcbG">看笔记</a></div>'
        self.assertEqual(self.extract(html), ["http://xhslink.com/o/6RRY1UzhcbG"])

    def test_https_is_matched_too(self) -> None:
        self.assertEqual(
            self.extract("https://xhslink.com/a/AbCd123"),
            ["https://xhslink.com/a/AbCd123"],
        )

    def test_trailing_punctuation_is_stripped(self) -> None:
        for suffix in (".", ",", ";", ":", ")"):
            with self.subTest(suffix=suffix):
                self.assertEqual(
                    self.extract(f"link http://xhslink.com/o/6RRY1UzhcbG{suffix}"),
                    ["http://xhslink.com/o/6RRY1UzhcbG"],
                )

    def test_cjk_punctuation_terminates_the_link(self) -> None:
        # A plain-text link glued to Chinese text must stop at the CJK
        # punctuation, matching the engine's terminator set — not swallow it.
        self.assertEqual(
            self.extract("看这个 http://xhslink.com/o/6RRY1UzhcbG，很好看。"),
            ["http://xhslink.com/o/6RRY1UzhcbG"],
        )
        self.assertEqual(
            self.extract("【http://xhslink.com/o/6RRY1UzhcbG】"),
            ["http://xhslink.com/o/6RRY1UzhcbG"],
        )

    def test_duplicates_are_removed_keeping_first_seen_order(self) -> None:
        text = (
            'first <a href="http://xhslink.com/o/AAA">a</a> '
            "then http://xhslink.com/o/BBB "
            "and http://xhslink.com/o/AAA again"
        )
        self.assertEqual(
            self.extract(text),
            ["http://xhslink.com/o/AAA", "http://xhslink.com/o/BBB"],
        )

    def test_explore_and_discovery_urls_are_extracted(self) -> None:
        self.assertEqual(
            self.extract(
                "https://www.xiaohongshu.com/explore/672451ee000000001a034bc6 "
                "https://www.xiaohongshu.com/discovery/item/6749f3370000000007031c8e "
                "http://xhslink.com/a/RVjdnIaGmsi2"
            ),
            [
                "https://www.xiaohongshu.com/explore/672451ee000000001a034bc6",
                "https://www.xiaohongshu.com/discovery/item/6749f3370000000007031c8e",
                "http://xhslink.com/a/RVjdnIaGmsi2",
            ],
        )

    def test_explore_and_discovery_inside_href_attribute(self) -> None:
        html = (
            '<a href="https://www.xiaohongshu.com/explore/672451ee000000001a034bc6">e</a>'
            '<a href="https://www.xiaohongshu.com/discovery/item/6749f3370000000007031c8e">d</a>'
        )
        self.assertEqual(
            self.extract(html),
            [
                "https://www.xiaohongshu.com/explore/672451ee000000001a034bc6",
                "https://www.xiaohongshu.com/discovery/item/6749f3370000000007031c8e",
            ],
        )

    def test_www_is_optional_on_xiaohongshu_and_rednote_hosts(self) -> None:
        self.assertEqual(
            self.extract("https://xiaohongshu.com/explore/672451ee000000001a034bc6"),
            ["https://xiaohongshu.com/explore/672451ee000000001a034bc6"],
        )
        self.assertEqual(
            self.extract("https://rednote.com/discovery/item/69fb56ec0000000035023a78"),
            ["https://rednote.com/discovery/item/69fb56ec0000000035023a78"],
        )

    def test_rednote_discovery_url_with_query_string(self) -> None:
        url = (
            "https://www.rednote.com/discovery/item/69fb56ec0000000035023a78"
            "?xsec_token=ABHQbS7zib07Px-XlsytiyAaYCj9HCiLxvT0Xr7jGED_Q="
            "&xsec_source=pc_user"
        )
        self.assertEqual(self.extract(f"see {url} please"), [url])

    def test_rednote_inside_href_attribute(self) -> None:
        html = (
            '<a href="https://www.rednote.com/discovery/item/69fb56ec0000000035023a78'
            '?xsec_token=ABC=&amp;xsec_source=pc_user">note</a>'
        )
        self.assertEqual(
            self.extract(html),
            [
                "https://www.rednote.com/discovery/item/69fb56ec0000000035023a78"
                "?xsec_token=ABC=&xsec_source=pc_user"
            ],
        )

    def test_query_string_is_kept(self) -> None:
        url = (
            "https://www.xiaohongshu.com/explore/672451ee000000001a034bc6"
            "?xsec_token=ABC123&source=web"
        )
        self.assertEqual(self.extract(f"see {url} please"), [url])

    def test_html_amp_in_query_string_is_decoded(self) -> None:
        html = (
            '<a href="https://www.xiaohongshu.com/explore/672451ee000000001a034bc6'
            '?xsec_token=ABC123&amp;source=web">note</a>'
        )
        self.assertEqual(
            self.extract(html),
            [
                "https://www.xiaohongshu.com/explore/672451ee000000001a034bc6"
                "?xsec_token=ABC123&source=web"
            ],
        )

    def test_unrelated_urls_are_ignored(self) -> None:
        text = (
            "https://www.xiaohongshu.com/explore/65a1b2c3 "
            "https://www.xiaohongshu.com/search/foo "
            "https://www.xiaohongshu.com/ "
            "https://www.rednote.com/search/foo "
            "https://example.com/xhslink.com/o/nope "  # host is example.com
            "http://xhslink.com/o/KEEP"
        )
        self.assertEqual(
            self.extract(text),
            [
                "https://www.xiaohongshu.com/explore/65a1b2c3",
                "http://xhslink.com/o/KEEP",
            ],
        )

    def test_multiple_links_across_lines(self) -> None:
        text = "http://xhslink.com/o/AAA\nsome prose\nhttp://xhslink.com/o/BBB\n"
        self.assertEqual(
            self.extract(text),
            ["http://xhslink.com/o/AAA", "http://xhslink.com/o/BBB"],
        )

    def test_empty_input_yields_no_output(self) -> None:
        self.assertEqual(self.extract(""), [])

    def test_text_without_links_yields_no_output(self) -> None:
        self.assertEqual(self.extract("just a note with no links at all"), [])


@unittest.skipUnless(shutil.which("bash"), "bash is required to run the script")
class DeleteNotesTest(unittest.TestCase):
    def test_only_notes_with_exported_links_are_selected(self) -> None:
        shared_link = "https://xhslink.com/o/shared"
        unrelated = [
            ("docs-note", "Instructions for sharing links from xhslink.com"),
            ("other-host", "https://example.com/xhslink.com/o/nope"),
            ("no-work", "https://xhslink.com/). and https://xhslink.com/?query"),
        ]
        matching = [
            ("first-note", f'<div>看笔记\n<a href="{shared_link}">share</a></div>'),
            ("duplicate-note", f"Same link: {shared_link}"),
        ]

        for records, expected_ids in (
            (unrelated, []),
            (unrelated + matching, ["first-note", "duplicate-note"]),
        ):
            with (
                self.subTest(expected_ids=expected_ids),
                tempfile.TemporaryDirectory() as temp,
            ):
                root = Path(temp)
                fixture = root / "notes"
                deleted = root / "deleted"
                stdout = root / "stdout"
                output_at_deletion = root / "output_at_deletion"
                fixture.write_text(
                    "".join(f"{note_id}\n{body}\x1e" for note_id, body in records),
                    encoding="utf-8",
                )
                uname = root / "uname"
                uname.write_text("#!/bin/sh\nprintf 'Darwin\\n'\n")
                osascript = root / "osascript"
                osascript.write_text(
                    "#!/bin/sh\n"
                    'if [ "$#" -eq 0 ]; then\n'
                    '    cat >/dev/null\n'
                    '    cat "$XHS_TEST_NOTES"\n'
                    "else\n"
                    "    shift\n"
                    '    printf "%s\\n" "$@" > "$XHS_TEST_DELETED"\n'
                    '    cp "$XHS_TEST_STDOUT" "$XHS_TEST_OUTPUT_AT_DELETION"\n'
                    '    printf "%s\\n" "$#"\n'
                    "fi\n"
                )
                for stub in (uname, osascript):
                    stub.chmod(0o755)
                env = {
                    **os.environ,
                    "PATH": f"{root}{os.pathsep}{os.environ['PATH']}",
                    "XHS_TEST_NOTES": str(fixture),
                    "XHS_TEST_DELETED": str(deleted),
                    "XHS_TEST_STDOUT": str(stdout),
                    "XHS_TEST_OUTPUT_AT_DELETION": str(output_at_deletion),
                }
                with stdout.open("w", encoding="utf-8") as output:
                    result = subprocess.run(
                        ["bash", str(SCRIPT), "--delete", "--yes"],
                        env=env,
                        stdout=output,
                        stderr=subprocess.PIPE,
                        text=True,
                    )
                self.assertEqual(result.returncode, 0, result.stderr)
                if expected_ids:
                    self.assertEqual(deleted.read_text().splitlines(), expected_ids)
                    self.assertEqual(stdout.read_text().splitlines(), [shared_link])
                    self.assertEqual(output_at_deletion.read_text(), stdout.read_text())
                else:
                    self.assertFalse(deleted.exists())
                    self.assertEqual(stdout.read_text(), "")


if __name__ == "__main__":
    unittest.main()
