// Helper for tests/test_fastlane_sweeps.py: reads [{watch, bar}] as JSON on stdin and prints what fastlane/sweep.js
// decides for each, so the Python test can compare it with quantum/sweeps.py detect() on the same bars.
import { sweepCheck } from "../fastlane/sweep.js";

if (process.env.NODE_TEST_CONTEXT) process.exit(0);        // "node --test tests/*.mjs" starts this file too: it holds no test, so it ends

let buf = "";
process.stdin.on("data", (d) => { buf += d; });
process.stdin.on("end", () => {
  const inp = JSON.parse(buf);
  process.stdout.write(JSON.stringify(inp.map((c) => sweepCheck(c.watch, c.bar))));
});
