// The real Lane (fastlane/worker.js) behind HTTP, with a fake ntfy and a fake GitHub, for tests/test_fast_send.py.
// Prints its port. /state shows what ntfy got from the lane (cf) and from the GitHub job (gh), and the lane's records.
import http from "node:http";
import { Lane } from "../fastlane/worker.js";

if (process.env.NODE_TEST_CONTEXT) process.exit(0);        // "node --test tests/*.mjs" starts this file too: it holds no test, so it ends

const cfg = JSON.parse(process.argv[2] || "{}");           // {cf: [statuses], gh: [statuses], busy: n = the job's first n requests get 409}
const m = new Map(), cf = [], gh = [], starts = [];
let busy = cfg.busy || 0;
const storage = { get: async (k) => (m.has(k) ? structuredClone(m.get(k)) : undefined), put: async (k, v) => { m.set(k, structuredClone(v)); } };
const lane = new Lane({ storage }, {
  FAST_NTFY_TOPIC: "fast-topic", EXPORT_TOKEN: "tok", SELF_URL: "https://lane.example/", GH_DISPATCH_TOKEN: "x", REPO: "o/r", WORKFLOW: "w", REF: "b",
  fetchImpl: async (u, i) => {
    if (String(u).startsWith("https://api.github.com/")) { starts.push(1); return { status: 204 }; }
    cf.push({ body: i.body, headers: i.headers });
    return { status: (cfg.cf || []).shift() || 200 };
  },
});
http.createServer(async (rq, rs) => {
  const body = await new Promise((ok) => { const b = []; rq.on("data", (x) => b.push(x)).on("end", () => ok(Buffer.concat(b))); });
  if (rq.url === "/state") return rs.end(JSON.stringify({ cf, gh, starts: starts.length, recs: m.get("recs") || [] }));
  if (rq.url.startsWith("/ntfy/")) {
    gh.push({ url: rq.url, body: body.toString("utf8"), title: rq.headers.title, priority: rq.headers.priority, tags: rq.headers.tags, actions: rq.headers.actions });
    rs.statusCode = (cfg.gh || []).shift() || 200;
    return rs.end("{}");
  }
  if (busy > 0 && rq.method === "POST" && !rq.url.startsWith("/test")) { busy--; rs.statusCode = 409; return rs.end("{}"); }
  const r = await lane.fetch(new Request(`http://lane${rq.url}`, { method: rq.method, headers: rq.headers, body: rq.method === "POST" ? body : undefined }));
  rs.statusCode = r.status;
  rs.end(await r.text());
}).listen(0, "127.0.0.1", function () { console.log(this.address().port); });
