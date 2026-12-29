"""Add the Animals, Birds, Fruits and Vegetables hubs to the "Related Learning" link block.

That block (<div class="nav-links"> containing "Shapes Hub") appears on about 180 pages but
linked only the alphabet, numbers, colors and shapes hubs. In the 2026-12-29 URL inspection
the vegetables hub was "URL is unknown to Google" and the birds and animals hubs were
"Crawled - currently not indexed"; they had 4, 6 and 14 inbound internal links against ~270
for shapes and alphabets.

The new links go right after the Shapes Hub link, with the same indentation. A hub is skipped
when the block already links it, or when the page is inside that hub's folder (those pages
already link "index.html" in their next/previous navigation).

Usage: python scripts/fix_hub_related_links.py [--dry-run]
"""
import glob
import os
import re
import sys

HUBS = [("animals", "Animals Hub"), ("birds", "Birds Hub"),
        ("fruits", "Fruits Hub"), ("vegetables", "Vegetables Hub")]
BLOCK = re.compile(r'<div class="nav-links">(.*?)</div>', re.S)
SHAPES = re.compile(r'(?P<indent>[ \t]*)<a href="/learn/shapes/index\.html">Shapes Hub</a>(?P<nl>\r?\n)')


def fix(path, text):
    m = BLOCK.search(text)
    if not m or "Shapes Hub</a>" not in m.group(1):
        return text, []
    block = m.group(1)
    rel = path.replace(os.sep, "/")
    added = []
    s = SHAPES.search(block)
    if not s:
        return text, []
    lines = ""
    for slug, label in HUBS:
        if f"/learn/{slug}/index.html" in block or rel.startswith(f"learn/{slug}/"):
            continue
        lines += f'{s.group("indent")}<a href="/learn/{slug}/index.html">{label}</a>{s.group("nl")}'
        added.append(slug)
    if not added:
        return text, []
    new_block = block[:s.end()] + lines + block[s.end():]
    return text[:m.start(1)] + new_block + text[m.end(1):], added


def main():
    dry = "--dry-run" in sys.argv
    changed = 0
    for path in sorted(glob.glob("**/*.html", recursive=True)):
        if path.startswith(("node_modules", ".git", "seo")):
            continue
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        new, added = fix(path, text)
        if added:
            changed += 1
            if not dry:
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(new)
    print(f"{'would change' if dry else 'changed'} {changed} files")


if __name__ == "__main__":
    main()
