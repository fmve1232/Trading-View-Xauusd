#!/usr/bin/env python3
"""v114 (operator, 2026-12-17: "I need footprint with free TradingView for xauusd spot market").

Appends the FOOTPRINT TABLE (source: audit/tools/ft_block_v114.pine) at the END of Visuals, so every existing input keeps
its position (F-A93): the website's footprint layout (down x up per price row, the last N candles, POC, delta) built from
the 1-minute bars a free plan can read. Display only; Visuals' engine copies (MX / SX / H2 blocks) are untouched.
`unfix()` is the exact inverse. Usage: python3 audit/tools/fix_v114.py (from the repo root)"""
V = "artefacts/XAUUSD_Quantum_5_5_Visuals.pine"
BLOCK = open("audit/tools/ft_block_v114.pine", encoding="utf-8").read()


def stamp(src, txt):
    L = src.split("\n")
    old = L[2]
    assert "BUILD STAMP" in old, old
    body = "// ║  BUILD STAMP — this file last CHANGED in " + txt
    L[2] = body + " " * (len(old) - len(body) - 1) + "║"
    return "\n".join(L)


def fix(src):
    assert BLOCK not in src
    return src.rstrip("\n") + "\n" + BLOCK


def unfix(src):
    i = src.index(BLOCK)
    return src[:i]


if __name__ == "__main__":
    s = open(V, encoding="utf-8").read()
    n = fix(s)
    assert unfix(n) == s.rstrip("\n") + "\n" == s, "not invertible"
    open(V, "w", encoding="utf-8").write(stamp(n, "v114  (footprint table, free plan)"))
    print("wrote", V)
