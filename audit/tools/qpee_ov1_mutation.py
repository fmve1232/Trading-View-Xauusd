"""Mutation test of QPEE-OV1 (quantum/research/qpee_ov1.py) against tests/test_qpee_ov1.py, on a scratch copy. Exit 1 when a mutant survives.

  python audit/tools/qpee_ov1_mutation.py [--list]"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REL = os.path.join("quantum", "research", "qpee_ov1.py")
M = [("daily value of the day itself", "if business_lag else D - 1", "if business_lag else D"),
     ("no business-day lag", "daily_sign(real, D, 1, 2)[inv]", "daily_sign(real, D, 1, 0)[inv]"),
     ("stale daily value accepted", "<= 7)", "<= 70)"),
     ("macro sign flipped", "out[ok] = -np.sign", "out[ok] = np.sign"),
     ("a zero sign still votes", "(sig != 0).all(0)", "(sig != 0).any(0)"),
     ("trends need not agree", 'np.where(tr["1h"] == tr["4h"], tr["1h"], 0.0)', 'tr["1h"]'),
     ("macro alone is a bias", "np.where(macro == micro, macro, 0.0)", "macro"),
     ("first month's level used", "np.isin(mk, keys[:2])", "np.isin(mk, keys[:1])"),
     ("already beyond still an event", "if j > 0 and side * (v[a] - c[j - 1]) <= 0:", "if j > 0:"),
     ("touching a level takes it", "side * (v[a] - ext[a:b]) > 0", "side * (v[a] - ext[a:b]) >= 0"),
     ("events with the bias", "if d != side:", "if d != -side:"),
     ("window one bar longer", 'np.searchsorted(X.t, t0 + WINDOW, side="left")) - 1', 'np.searchsorted(X.t, t0 + WINDOW, side="right"))'),
     ("no room for the horizon", "if kmax + B.HOR >= n:", "if kmax >= n:"),
     ("fill on a touch", "d * (adv[k] - (lim - d * hs[k])) <= 0", "d * (adv[k] - lim) <= 0"),
     ("no cancellation at +10", "if d * (fav[k] - up) >= 0:\n            return {\"state\": \"CANCELLED\", \"end\": k}\n        if d * (X.o[k]", "if d * (X.o[k]"),
     ("gap beyond the stop filled", "if d * (X.o[k] - (lim - d * SL * s)) <= 0:", "if False:"),
     ("target in the fill bar", '"k": k, "kt0": k + 1, "E": float(min', '"k": k, "kt0": k, "E": float(min'),
     ("no better open", "float(min(lim, X.o[k]) if d == 1 else max(lim, X.o[k]))", "float(lim)"),
     ("reclaim without overshoot", "if d * (ext - dn) <= 0 and d * (X.c[k]", "if d * (X.c[k]"),
     ("reclaim on a wick", "d * (X.c[k] - fav[k - 1]) > 0", "d * (fav[k] - fav[k - 1]) > 0"),
     ("reclaim not cancelled", 'if d * (fav[k] - up) >= 0:\n            return {"state": "CANCELLED", "end": k}\n        if d * (ext', "if d * (ext"),
     ("reclaim enters after the window", "if k + 1 > km:", "if False:"),
     ("no minimum stop", "max(dist + RC_BUF * s, RC_MIN * s)", "dist + RC_BUF * s"),
     ("wide reclaim stop taken", "if dist < 0 or sl > SL * s:", "if dist < 0:"),
     ("entry beyond the extreme taken", "if dist < 0 or sl > SL * s:", "if sl > SL * s:"),
     ("overlapping positions", 'if ev["i"] < busy:', "if False:"),
     ("order still alive at its close", 'if ev["i"] < busy:', 'if ev["i"] <= busy:'),
     ("position not held", 'busy = z["T"][TP]["j"]', "pass"),
     ("control on the same date", "c = c[td[c] != td[k]]", "pass"),
     ("second control from the day itself", 'td[k], side="right"): np', 'td[k], side="left"): np'),
     ("second control over 14 days", "td[k] + AFTER_DAYS", "td[k] + 2 * AFTER_DAYS"),
     ("second control any volatility", "c = c[self.terc[c] == self.terc[k]]", "pass"),
     ("one control is enough", 'max(res[c]["+10"]["lift"]["p"], res[c]["+10"]["lift_after"]["p"])', 'min(res[c]["+10"]["lift"]["p"], res[c]["+10"]["lift_after"]["p"])'),
     ("second control ignored in the periods", 'pos(p["lift"]) and pos(p["lift_after"])', 'pos(p["lift"])'),
     ("control clock ignored", "pick = c[gap <= 60]", "pick = c"),
     ("control any volatility", "vol[a] <= q[0], 0", "vol[a] <= q[0], 1"),
     ("control sees its own bar", "self.terc = np.r_[0, terc[:-1]]", "self.terc = terc"),
     ("control with its own stop", 'z["sl_s"] * s, T * s)[0]', "SL * s, T * s)[0]"),
     ("control direction flipped", 'int(k), int(k), z["d"], X.o[k]', 'int(k), int(k), -z["d"], X.o[k]'),
     ("map ignores the order in a bar", "if kf is not None and kf < ka:", "if kf is not None and kf <= ka:"),
     ("map returns in the same bar", "fav[ka + 1:] >= 0", "fav[ka:] >= 0"),
     ("map depth without the return bar", "ka + 2 + int(back[0])", "ka + 1 + int(back[0])"),
     ("resampling trades, not days", "u, inv = np.unique(days, return_inverse=True)", "u, inv = np.unique(np.arange(len(v)), return_inverse=True)"),
     ("a timeout counts as decided", 'dec = [z for z in trs if z["T"][T]["out"] != "TIMEOUT"]', "dec = list(trs)"),
     ("no Holm", "for c, hp in zip(CANDS, ps):", 'for c, hp in zip(CANDS, [max(res[c]["+10"]["lift"]["p"], res[c]["+10"]["lift_after"]["p"]) for c in CANDS]):'),
     ("net R by its mean", 'a["net_r"]["ci95"][0] > 0', 'a["net_r"]["mean"] > 0'),
     ("no minimum of trades", 'a["decided"] >= MIN_DECIDED', "True"),
     ("one period is enough", '"both_periods": all(', '"both_periods": any('),
     ("ninety by the rate", 'a["wilson95"][0] >= 0.90', 'a["wilson95"][1] >= 0.90'),
     ("the study may run again", "if os.path.exists(a.out):", "if False:"),
     ("gate ignores the real yield", "all(checks.values()), \"input_sha256\"", "checks[\"dxy_95\"], \"input_sha256\""),
     ("gate accepts a short gold file", "df.index[-1] >= GOLD_LAST", "df.index[-1] >= CUT - pd.Timedelta(days=60)")]


def one(m) -> tuple[str, bool]:
    name, a, b = m
    with tempfile.TemporaryDirectory() as d:
        for x in ("quantum", "tests", "audit", "docs", "research/registrations", "conftest.py"):
            src = os.path.join(ROOT, x)
            if os.path.isdir(src):
                ig = shutil.ignore_patterns("__pycache__", "fixtures", "results", "*.png")
                shutil.copytree(src, os.path.join(d, x), ignore=ig) if x != "docs" else shutil.copytree(os.path.join(src, "multibot", "evidence", "broker_2026-12-12"), os.path.join(d, x, "multibot", "evidence", "broker_2026-12-12"))
            elif os.path.exists(src):
                shutil.copy(src, os.path.join(d, x))
        p = os.path.join(d, REL)
        with open(p, encoding="utf-8") as f:
            s = f.read()
        if s.count(a) != 1:
            return f"{name}: anchor found {s.count(a)} times", False
        with open(p, "w", encoding="utf-8") as f:
            f.write(s.replace(a, b))
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "tests/test_qpee_ov1.py"], cwd=d, capture_output=True, text=True,
                           env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
        return name, r.returncode != 0


def main() -> int:
    if "--list" in sys.argv:
        print("\n".join(m[0] for m in M))
        return 0
    if one(("unmutated copy", "REG = \"QPEE-OV1\"\n", "REG = \"QPEE-OV1\"\n"))[1]:
        print("the unmutated copy fails: nothing can be concluded")
        return 1
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(one, M))
    alive = [n for n, k in res if not k]
    print(f"{len(res) - len(alive)} of {len(res)} mutants killed" + (f"; ALIVE: {alive}" if alive else ""))
    return 1 if alive else 0


if __name__ == "__main__":
    raise SystemExit(main())
