// Helper for tests/test_fastlane.py: reads {cases, rounds, days} as JSON on stdin and prints what fastlane/rule.js
// decides for each, so the Python test can compare it with quantum/confirm_entry.py on the same inputs.
import { evaluate, round2, tradingDay } from "../fastlane/rule.js";

if (process.env.NODE_TEST_CONTEXT) process.exit(0);        // "node --test tests/*.mjs" starts this file too: it holds no test, so it ends

let buf = "";
process.stdin.on("data", (d) => { buf += d; });
process.stdin.on("end", () => {
  const inp = JSON.parse(buf);
  const out = {
    cases: inp.cases.map((c) => evaluate(c.setup, c.bars, c.c1, c.t_now)),
    rounds: inp.rounds.map(round2),
    days: inp.days.map(tradingDay),
  };
  process.stdout.write(JSON.stringify(out));
});
