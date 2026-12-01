// Helper for tests/test_fastlane_sweeps.py: reads [{watch, bar}] as JSON on stdin and prints what fastlane/sweep.js
// decides for each, so the Python test can compare it with quantum/sweeps.py detect() on the same bars.
import { sweepCheck } from "../fastlane/sweep.js";

let buf = "";
process.stdin.on("data", (d) => { buf += d; });
process.stdin.on("end", () => {
  const inp = JSON.parse(buf);
  process.stdout.write(JSON.stringify(inp.map((c) => sweepCheck(c.watch, c.bar))));
});
