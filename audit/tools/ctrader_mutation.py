"""Mutation test of the relay's cTrader demo feed (operator 2026-12-18: "I want tick data to be updated on every second.
I have opened a demo account on CTrader"): each mutant breaks one promise of relay/ctrader.js or its hub wiring in
relay/worker.js on a scratch copy (the port, the demo account only, the gold symbol, the price scale, masked frames,
fragments, token renewal and keeping, the operator's new tokens, set-up pauses, the heartbeat and silence, timestamps,
another symbol's quotes, no key in the meta, the spread average, gold's trading hours, /tape), and tests/ctrader.test.mjs
must fail on it. A mutant that survives means that promise is not really tested.

  python3 audit/tools/ctrader_mutation.py

Standard library and node. Each scratch copy is made in a fresh temporary directory carrying a marker file, and only a
directory with that marker is ever deleted. Exit code 0 when every mutant is killed."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MARK = ".ctrader_mutation_scratch"
SRC = {f: open(os.path.join(ROOT, "relay", f), encoding="utf-8").read() for f in ("ctrader.js", "worker.js")}
M = [("ctrader.js", "export const CT_PORT = 5036;", "export const CT_PORT = 5035;", "wrong port"),
     ("ctrader.js", "x.ctidTraderAccountId != null && x.isLive !== true", "x.ctidTraderAccountId != null", "a live account used"),
     ("ctrader.js", 'return s.find((x) => key(x) === "XAUUSD") || ', "return ", "exact XAUUSD not preferred"),
     ("ctrader.js", ": prev ? prev.bid : null;", ": null;", "an omitted bid forgotten"),
     ("ctrader.js", "export const CT_PRICE = 100000;", "export const CT_PRICE = 1000;", "wrong price scale"),
     ("ctrader.js", "out[0] = 0x80 | op;\n  if (n < 126) out[1] = 0x80 | n;", "out[0] = 0x80 | op;\n  if (n < 126) out[1] = n;", "small frames unmasked"),
     ("ctrader.js", "if (fin) { out.push({ op: this.frag.op, data: concat(...this.frag.parts) }); this.frag = null; }", "", "fragments never joined"),
     ("ctrader.js", 'if (this.d.storage) await this.d.storage.put("ct_tok", this.tok);', "", "renewed token not kept"),
     ("ctrader.js", "if (st && st.access && st.refresh && st.seed === seed) return st;", "if (st && st.access && st.refresh) return st;", "operator's new tokens ignored"),
     ("ctrader.js", "this.fail(why, SETUP_ERRORS.has(code));", "this.fail(why, false);", "wrong keys retried every minute"),
     ("ctrader.js", "this.raw(1, enc.encode(msg(PT.HEARTBEAT, {})));", "", "no heartbeat"),
     ("ctrader.js", "if (this.lastMsg && this.now() - this.lastMsg > CT_SILENT_MS)", "if (false)", "silence never noticed"),
     ("ctrader.js", "symbolId: [this.symbol.id], subscribeToSpotTimestamp: true", "symbolId: [this.symbol.id], subscribeToSpotTimestamp: false", "no spot timestamps"),
     ("ctrader.js", "if (!this.symbol || Number(p.symbolId) !== this.symbol.id) return;", "if (!this.symbol) return;", "another symbol's quotes taken"),
     ("ctrader.js", "ask: this.quote ? this.quote.ask : null, spots: this.spots,", "ask: this.quote ? this.quote.ask : null, spots: this.spots, tok: this.tok,", "a token in the meta"),
     ("ctrader.js", "if (TOKEN_ERRORS.has(code)) {", "if (false) {", "expired token not renewed"),
     ("worker.js", "b.sps = (b.sps || 0) + sp; b.spk = (b.spk || 0) + 1;", "b.spk = (b.spk || 0) + 1; b.sps = sp;", "spread not averaged"),
     ("worker.js", "return ctConfigured(this.env) && alwaysOn(this.env) && this.marketOpen(now); }", "return ctConfigured(this.env) && alwaysOn(this.env); }", "runs while gold is shut"),
     ("worker.js", "if (!ctConfigured(this.env) && !this.ctTape.bars.size) return null;", "", "hello claims a feed that is not set up"),
     ("worker.js", "ct: { meta: this.ctMeta(now), minutes: this.ctMin } };", "};", "cTrader minutes missing from /tape")]


def run(f: str, a: str, b: str) -> bool:
    """True when the tests fail on the mutant (killed)."""
    t = tempfile.mkdtemp(prefix="ctmut_")
    open(os.path.join(t, MARK), "w").close()
    try:
        shutil.copytree(os.path.join(ROOT, "relay"), os.path.join(t, "relay"))
        shutil.copytree(os.path.join(ROOT, "scheduler"), os.path.join(t, "scheduler"))
        os.makedirs(os.path.join(t, "tests"))
        shutil.copy(os.path.join(ROOT, "tests", "ctrader.test.mjs"), os.path.join(t, "tests"))
        with open(os.path.join(t, "relay", f), "w", encoding="utf-8") as fh:
            fh.write(SRC[f].replace(a, b, 1))
        r = subprocess.run(["node", "--test", os.path.join(t, "tests", "ctrader.test.mjs")], capture_output=True, text=True, timeout=180)
        return r.returncode != 0                      # not the printed text: newer Node versions print "fail 0" without the "#"
    finally:
        if os.path.exists(os.path.join(t, MARK)):
            shutil.rmtree(t)


def main() -> int:
    killed = 0
    for f, a, b, name in M:
        if a not in SRC[f]:
            print(f"MISAIMED {name}: the original text is not in relay/{f}")
            return 2
        k = run(f, a, b)
        killed += k
        print("KILLED  " if k else "SURVIVED", name)
    print(f"{killed} of {len(M)} mutants killed")
    return 0 if killed == len(M) else 1


if __name__ == "__main__":
    sys.exit(main())
