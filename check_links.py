#!/usr/bin/env python3
"""Check local links in every HTML page of this static site.

Usage:
    python check_links.py [site-root]

By default the directory containing this script is used as the site root.
Every *.html file below it is scanned for href/src attributes and for
path-like strings inside inline <script> blocks. Each local target is
normalized relative to the HTML file that contains the link and checked
for existence. External URLs, mailto/data/javascript/other schemes, and
same-document #anchors are ignored.

Prints a list of broken links and exits 1 if any remain, otherwise prints
an OK summary and exits 0.
"""

from __future__ import annotations

import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

# Schemes/prefixes that are not files on disk.
SKIP_PREFIXES = (
    "#", "//",
    "http:", "https:", "ftp:", "ftps:", "mailto:", "tel:", "sms:",
    "data:", "javascript:", "about:", "blob:", "file:", "chrome:",
    "view-source:", "vbscript:",
)

# Strings in inline JavaScript that look like a relative/site-root file path.
_EXTS = (r"html?|htm|pdf|docx?|xlsx?|pptx?|csv|tsv|css|js|mjs|json|xml|"
         r"txt|md|png|jpe?g|gif|svg|webp|ico|woff2?|map")
JS_PATH_RE = re.compile(
    r"^[./\\A-Za-z0-9_%+@-]+(?:/[./A-Za-z0-9_%+@-]+)*\."
    r"(?:" + _EXTS + r")(?:[?#][^\s\"'`]*)?$",
    re.IGNORECASE,
)
JS_STRING_RE = re.compile(r"[\"'`]([^\"'`\r\n]+)[\"'`]")


class LinkParser(HTMLParser):
    """Collect href/src attribute values and path-like inline JS strings."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self._in_script = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "script":
            self._in_script = True
        for name, value in attrs:
            if name.lower() in ("href", "src") and value:
                self.links.append(value)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if name.lower() in ("href", "src") and value:
                self.links.append(value)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script":
            self._in_script = False

    def handle_data(self, data: str) -> None:
        if not self._in_script:
            return
        for match in JS_STRING_RE.finditer(data):
            candidate = match.group(1).strip()
            if JS_PATH_RE.match(candidate) and not candidate.lower().startswith(SKIP_PREFIXES):
                self.links.append(candidate)


def local_target(raw: str, source: Path, root: Path) -> Path | None:
    """Resolve a link to a filesystem path, or None if it is not local."""
    raw = raw.strip()
    if not raw or raw.lower().startswith(SKIP_PREFIXES):
        return None

    # Drop the fragment and query string before looking on disk.
    clean = raw.split("#", 1)[0].split("?", 1)[0].strip()
    if not clean:
        return None
    parts = urlsplit(clean)
    if parts.scheme or parts.netloc:
        return None

    clean = unquote(parts.path).replace("\\", "/")
    if clean.startswith("/"):
        # Site-root-absolute path: /assets/... means <site-root>/assets/...
        target = root / clean.lstrip("/")
    else:
        target = source.parent / clean
    return Path(os.path.normpath(str(target)))


def display_path(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def main(argv: list[str]) -> int:
    root = Path(argv[1]).resolve() if len(argv) > 1 else Path(__file__).resolve().parent
    if not root.is_dir():
        print(f"Error: site root is not a directory: {root}", file=sys.stderr)
        return 2

    html_files = sorted(
        p for p in root.rglob("*.html")
        if not any(part.startswith(".") for part in p.relative_to(root).parts)
    )
    broken: list[tuple[str, str, str]] = []
    seen: set[tuple[str, str]] = set()
    checked = 0

    for html_file in html_files:
        try:
            text = html_file.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as exc:
            broken.append((display_path(html_file, root), "<unreadable file>", str(exc)))
            continue

        parser = LinkParser()
        parser.feed(text)
        parser.close()

        for raw in parser.links:
            target = local_target(raw, html_file, root)
            if target is None:
                continue
            checked += 1
            if target.exists():
                continue
            source_rel = display_path(html_file, root)
            target_rel = display_path(target, root)
            key = (source_rel, target_rel)
            if key in seen:
                continue
            seen.add(key)
            broken.append((source_rel, raw, target_rel))

    print(f"Scanned {len(html_files)} HTML file(s) in {root}; checked {checked} local link(s).")
    if broken:
        print(f"\nBROKEN LINKS ({len(broken)}):")
        for source, raw, target in broken:
            print(f"  {source}: {raw!r} -> {target} (not found)")
        print(f"\nFAIL: {len(broken)} broken local link(s).")
        return 1

    print("OK: all local links resolve to existing files.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
