"""
Moves a page's first AdSense unit down when it sits at the top of the content
(less than MIN_ABOVE characters of visible text between the <h1> and the unit,
or above the <h1>). The unit, with its push({}) script, goes before the first
later <h2> that has at least MIN_ABOVE characters of visible text above it
(counted from the <h1>) and MIN_BELOW below it, and that is not inside a grid,
flex row or card container. Ad count per page is unchanged. Same rules as
commit a1f6041 (2026-11-03), which moved 387 pages.

Usage:
  python scripts/fix_move_top_ad.py [--dry-run] [--exclude REGEX]
"""
import os
import re
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXCLUDE_DIRS = {"mockups", "templates", "seo", ".git", "node_modules", "scripts"}
DRY_RUN = "--dry-run" in sys.argv
EXCLUDE = re.compile(sys.argv[sys.argv.index("--exclude") + 1]) if "--exclude" in sys.argv else None
MIN_ABOVE, MIN_BELOW = 300, 250

UNIT_RE = re.compile(
    r'[ \t]*<ins class="adsbygoogle".*?</ins>\s*<script>\s*\(adsbygoogle = window\.adsbygoogle \|\| \[\]\)\.push\(\{\}\);\s*</script>[ \t]*\r?\n?',
    re.S)
H1_RE = re.compile(r"<h1[\s>]", re.I)
LAYOUT_CLASS = re.compile(r"\b(grid|row|flex|cards?|columns?|carousel|gallery)\b|-grid\b|-row\b|-cards\b", re.I)
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def visible_len(html):
    html = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", html)
    return len(re.sub(r"\s+", " ", text).strip())


class H2Finder(HTMLParser):
    """Records each <h2>'s offset and whether a layout container encloses it."""
    def __init__(self, src):
        super().__init__(convert_charrefs=True)
        self.src, self.stack, self.h2s = src, [], []
        self.line_starts = [0] + [m.end() for m in re.finditer(r"\n", src)]

    def handle_starttag(self, tag, attrs):
        off = self.line_starts[self.getpos()[0] - 1] + self.getpos()[1]
        cls = dict(attrs).get("class") or ""
        style = dict(attrs).get("style") or ""
        layout = bool(LAYOUT_CLASS.search(cls)) or "display:flex" in style.replace(" ", "") or "display:grid" in style.replace(" ", "")
        if tag == "h2":
            self.h2s.append((off, any(l for _, l in self.stack) or layout))
        if tag not in VOID:
            self.stack.append((tag, layout))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break


def plan(src):
    """Return (new_src, reason). new_src is None when the page is left alone."""
    unit = UNIT_RE.search(src)
    h1 = H1_RE.search(src)
    if not unit or not h1:
        return None, "no unit or no h1"
    if unit.start() > h1.start() and visible_len(src[h1.start():unit.start()]) >= MIN_ABOVE:
        return None, "first unit already below content"
    rest = src[:unit.start()] + src[unit.end():]
    body_end = rest.lower().rfind("</main>")
    if body_end == -1:
        body_end = rest.lower().rfind("</body>")
    h1r = H1_RE.search(rest)
    p = H2Finder(rest)
    p.feed(rest)
    for off, in_layout in p.h2s:
        if off <= h1r.start() or in_layout:
            continue
        if visible_len(rest[h1r.start():off]) < MIN_ABOVE:
            continue
        if visible_len(rest[off:body_end]) < MIN_BELOW:
            break
        # if the <h2> opens its section/div (only whitespace before it), go before that wrapper
        while True:
            m = re.search(r"<(section|div|article|header)\b[^>]*>\s*$", rest[:off], re.I)
            if not m:
                break
            off = m.start()
        line_start = rest.rfind("\n", 0, off) + 1
        block = unit.group(0)
        if not block.endswith("\n"):
            block += "\r\n" if "\r\n" in src else "\n"
        new = rest[:line_start] + block + rest[line_start:]
        if new.count('class="adsbygoogle"') != src.count('class="adsbygoogle"'):
            return None, "ad count changed"
        # don't stack: no other unit right next to the new spot
        around = new[max(0, line_start - 400):line_start + len(block) + 400]
        if around.count('class="adsbygoogle"') > 1 and visible_len(around) < 200:
            return None, "would stack with another unit"
        return new, "moved"
    return None, "no suitable h2"


def main():
    moved, left = [], {}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS and not d.startswith(".")]
        for fn in filenames:
            if not fn.endswith(".html"):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, ROOT).replace("\\", "/")
            if EXCLUDE and EXCLUDE.search(rel):
                continue
            with open(fp, encoding="utf-8", newline="") as fh:
                src = fh.read()
            new, why = plan(src)
            if new is None:
                if why not in ("no unit or no h1", "first unit already below content"):
                    left.setdefault(why, []).append(rel)
                continue
            moved.append(rel)
            if not DRY_RUN:
                with open(fp, "w", encoding="utf-8", newline="") as fh:
                    fh.write(new)
    print(("Would move" if DRY_RUN else "Moved") + f" the top unit on {len(moved)} page(s).")
    for why, rels in left.items():
        print(f"Left {len(rels)} top-unit page(s): {why}")
        for r in rels:
            print("  " + r)
    if "-v" in sys.argv:
        for r in moved:
            print("  moved " + r)


if __name__ == "__main__":
    main()
