"""The website's web view on every device (operator 2026-12-09: "make the Web view default for mobile and web or any
other type as I'll zoom in or out in mobile if required").

A phone in Chrome's "Desktop site" mode lays the page out about 980 px wide; the page's own viewport width can be
overridden there, so the width-based @media rules put the page in its narrow layout (stacked dashboard, the right panel
under the chart). With <html class="web-view"> the page lays out 1600 px wide (the operator's screen) and every
width-based rule acts as it does at 1600 px, whatever width the browser reports:

  * a rule that holds at 1600 px and at every narrower width (only max-width >= 1600) is left as it is;
  * a rule that does not hold at 1600 px (a narrow layout) applies only without web view: each selector gets
    html:not(.web-view) in front, so nothing is deleted;
  * a rule that holds at 1600 px but not below it (a min-width) applies only without web view inside its @media, and a
    copy follows it with html.web-view in front of each selector, unconditional.

  python3 audit/tools/webview_css.py site/style.css            # rewrite in place (idempotent)
  python3 audit/tools/webview_css.py site/style.css --check    # exit 1 if a width rule is not in that form

Display only (site/), outside the freeze key.
"""
from __future__ import annotations

import re
import sys

W = 1600
NOT = "html:not(.web-view)"
ON = "html.web-view"
COPY_MARK = "/* web-view copy */"


def _skip_comment(s: str, j: int) -> int:
    return s.index("*/", j + 2) + 2 if s.startswith("/*", j) else j


def blocks(s: str):
    """Top-level @media blocks: (start, body_start, end, prelude)."""
    out, j, n = [], 0, len(s)
    depth = 0
    while j < n:
        if s.startswith("/*", j):
            j = _skip_comment(s, j)
            continue
        c = s[j]
        if depth == 0 and s.startswith("@media", j):
            k = s.index("{", j)
            prelude = s[j + 6:k].strip()
            d, m = 1, k + 1
            while d:
                if s.startswith("/*", m):
                    m = _skip_comment(s, m)
                    continue
                d += {"{": 1, "}": -1}.get(s[m], 0)
                m += 1
            out.append((j, k + 1, m, prelude))
            j = m
            continue
        depth += {"{": 1, "}": -1}.get(c, 0)
        j += 1
    return out


def width_terms(prelude: str):
    """[[('min'|'max', px), ...] per comma-separated query]; None when the prelude has no width condition."""
    if "width" not in prelude:
        return None
    qs = []
    for part in prelude.split(","):
        qs.append([(a, int(b)) for a, b in re.findall(r"\((min|max)-width:\s*(\d+)px\)", part)])
    return qs


def holds(terms, w: int) -> bool:
    return any(all(w >= v if k == "min" else w <= v for k, v in q) for q in terms)


def kind(terms) -> str:
    """'keep' (holds at 1600 and every narrower width), 'narrow' (not at 1600), 'wide' (at 1600, not at every narrower)."""
    if not holds(terms, W):
        return "narrow"
    return "keep" if all(holds(terms, w) for w in range(1, W + 1, 7)) and holds(terms, 1) else "wide"


def split_selectors(sel: str):
    out, depth, cur = [], 0, ""
    for ch in sel:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [x.strip() for x in out if x.strip()]


def prefix(sel: str, pre: str) -> str:
    s = sel.strip()
    if s.startswith(pre):
        return s
    tail = pre[len("html"):]                       # ":not(.web-view)" or ".web-view"
    if s.startswith(":root" + tail) or s.startswith("html" + tail):
        return s
    if s.startswith(":root"):
        return ":root" + tail + s[len(":root"):]
    if re.match(r"html\b", s):
        return "html" + tail + s[len("html"):]
    return f"{pre} {s}"


def rules(body: str):
    """(selector, declarations) of each rule in a block body; comments between rules are dropped from the parse."""
    out, j, n = [], 0, len(body)
    while j < n:
        if body.startswith("/*", j):
            j = _skip_comment(body, j)
            continue
        if body[j].isspace():
            j += 1
            continue
        k = body.index("{", j)
        m = body.index("}", k)
        out.append((body[j:k].strip(), body[k + 1:m].strip()))
        j = m + 1
    return out


def prefixed(body: str, pre: str) -> str:
    def one(m):
        sel = m.group(1)
        return ", ".join(prefix(x, pre) for x in split_selectors(sel)) + " {"
    # each rule's selector list is the text between the previous "}" (or the start) and its "{", comments excluded
    out, j, n = [], 0, len(body)
    while j < n:
        if body.startswith("/*", j):
            e = _skip_comment(body, j)
            out.append(body[j:e])
            j = e
            continue
        if body[j] in " \t\r\n}":
            out.append(body[j])
            j += 1
            continue
        k = body.index("{", j)
        m = body.index("}", k)
        out.append(re.sub(r"^(.*)\{$", one, body[j:k + 1], flags=re.S))
        out.append(body[k + 1:m + 1])
        j = m + 1
    return "".join(out)


def unprefix(sel: str) -> str:
    """The selector as written before the NOT prefix was put in front of it."""
    s = sel.strip()
    if s.startswith(NOT + " "):
        return s[len(NOT) + 1:].strip()
    for root in (":root", "html"):
        if s.startswith(root + ":not(.web-view)"):
            return root + s[len(root + ":not(.web-view)"):]
    return s


def web_copy(body: str) -> str:
    """The unconditional html.web-view copy of a wide block's rules (one line)."""
    return " ".join(f"{', '.join(prefix(unprefix(x), ON) for x in split_selectors(sel))} {{ {' '.join(dec.split())} }}"
                    for sel, dec in rules(body))


def _copy_span(s: str, end: int, n: int):
    """(start, end) of the web-view copy of a block ending at `end` (its marker and its n rules), or None."""
    rest = s[end:]
    lead = len(rest) - len(rest.lstrip())
    if not rest.lstrip().startswith(COPY_MARK):
        return None
    a = j = end + lead
    for _ in range(n):
        j = s.index("}", j) + 1
    return a, j


def transform(s: str) -> str:
    out, last = [], 0
    for start, bstart, end, prelude in blocks(s):
        terms = width_terms(prelude)
        if terms is None:
            continue
        k = kind(terms)
        body = s[bstart:end - 1]
        if k == "keep":
            continue
        out.append(s[last:start])
        out.append(s[start:bstart] + prefixed(body, NOT) + "}")
        last = end
        if k == "wide":                       # (re)write the copy, so an edited original never leaves a stale copy
            span = _copy_span(s, end, len(rules(body)))
            out.append(f"\n{COPY_MARK} {web_copy(body)}")
            if span:
                last = span[1]
    out.append(s[last:])
    return "".join(out)


def problems(s: str) -> list[str]:
    bad = []
    for start, bstart, end, prelude in blocks(s):
        terms = width_terms(prelude)
        if terms is None:
            continue
        k = kind(terms)
        if k == "keep":
            continue
        body = s[bstart:end - 1]
        for sel, _ in rules(body):
            for x in split_selectors(sel):
                if not (x.startswith(NOT) or x.startswith(":root:not(.web-view)")):
                    bad.append(f"@media {prelude}: {x} applies in web view")
        if k == "wide":
            span = _copy_span(s, end, len(rules(body)))
            if span is None:
                bad.append(f"@media {prelude}: no web-view copy after it")
            elif s[span[0]:span[1]] != f"{COPY_MARK} {web_copy(body)}":
                bad.append(f"@media {prelude}: its web-view copy differs from the rules in it")
    return bad


def main(argv) -> int:
    path = argv[1]
    s = open(path, encoding="utf-8").read()
    if "--check" in argv:
        bad = problems(s)
        print("\n".join(bad) if bad else f"{path}: every width rule is in web-view form")
        return 1 if bad else 0
    t = transform(s)
    open(path, "w", encoding="utf-8").write(t)
    print(f"{path}: rewritten; problems left: {len(problems(t))}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
