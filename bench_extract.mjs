#!/usr/bin/env node
// Node 18+ port of bench_extract.py: same pages, providers and metrics, zero dependencies.
//   SPECSTREAM_API_KEY=... node bench_extract.mjs [--limit 5] [--providers specstream,local_text]
//   node bench_extract.mjs --offline-sample
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const API = (process.env.SPECSTREAM_API_URL || "https://api.specstream.ai").replace(/\/$/, "");
const PRICE = { specstream: 0.8, firecrawl: 0.8, local_text: 0, raw_html: 0 };
const arg = (n, d) => { const i = process.argv.indexOf(n); return i > -1 ? process.argv[i + 1] : d; };
const words = (t) => (t.match(/[\p{L}\p{N}]+(?:['’][\p{L}\p{N}]+)?/gu) || []).length;
const tokens = (t) => Math.floor((t.length + 3) / 4);
const median = (a) => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const BOIL = /\b(cookie|cookies|sign in|log in|subscribe|newsletter|privacy policy|terms of (use|service)|all rights reserved|skip to (main )?content|accept all|menu)\b/i;
const boilerplate = (t) => { const l = t.split("\n").map((x) => x.trim()).filter(Boolean); return l.length ? l.filter((x) => /^\s*(?:[-*+]\s*)?\[[^\]]*\]\([^)]*\)\s*$/.test(x) || (x.length < 80 && BOIL.test(x))).length / l.length : 0; };
const htmlToText = (h) => h.replace(/<(script|style|noscript|svg|template|head)\b[\s\S]*?<\/\1>/gi, "").replace(/<\/?(p|div|section|article|li|tr|br|h[1-6]|pre|table|ul|ol)\b[^>]*>/gi, "\n").replace(/<[^>]+>/g, "").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").split("\n").map((x) => x.replace(/\s+/g, " ").trim()).filter(Boolean).join("\n");

if (process.argv.includes("--offline-sample")) {
  const run = JSON.parse(readFileSync(join(HERE, "results/sample_run.json"), "utf8"));
  console.log(`Recorded run: ${run.recorded_at} (${run.urls.length} pages)\n`);
  console.table(run.summary);
  process.exit(0);
}
const key = (process.env.SPECSTREAM_API_KEY || "").trim();
let providers = arg("--providers", Object.keys(PRICE).join(",")).split(",");
if (!key) { console.error("SPECSTREAM_API_KEY is not set, so the SpecStream rows are skipped. Free $2 credit: https://specstream.ai/signup"); providers = providers.filter((p) => !["specstream", "firecrawl"].includes(p)); }
if (!providers.includes("raw_html")) providers.push("raw_html");
const urls = JSON.parse(readFileSync(join(HERE, "urls.json"), "utf8")).map((u) => u.url).slice(0, Number(arg("--limit", 0)) || undefined);

const post = async (path, body) => { const r = await fetch(API + path, { method: "POST", headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(90000) }); if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); };
const fetchHtml = async (u) => { const r = await fetch(u, { headers: { "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/131.0 Safari/537.36" }, signal: AbortSignal.timeout(60000) }); if (!r.ok) throw new Error(`HTTP ${r.status}`); if (!(r.headers.get("content-type") || "").includes("html")) throw new Error("not HTML"); return r.text(); };
async function runOne(p, u) {
  const t0 = performance.now();
  try {
    let text;
    if (p === "specstream") { const res = (await post("/v1/extract", { urls: [u], format: "markdown" })).data.results[0]; if (res.status !== "ok") throw new Error(res.status); text = res.text || ""; }
    else if (p === "firecrawl") { const o = await post("/firecrawl/v1/scrape", { url: u, formats: ["markdown"] }); if (!o.success) throw new Error("failed"); text = o.data.markdown || ""; }
    else { const h = await fetchHtml(u); text = p === "raw_html" ? h : htmlToText(h); }
    return { p, u, ok: !!text.trim(), ms: Math.round(performance.now() - t0), text };
  } catch (e) { return { p, u, ok: false, ms: Math.round(performance.now() - t0), text: "", error: String(e.message || e) }; }
}
const rows = [];
for (const u of urls) rows.push(...(await Promise.all(providers.map((p) => runOne(p, u)))));
const htmlTok = Object.fromEntries(rows.filter((r) => r.p === "raw_html" && r.ok).map((r) => [r.u, tokens(r.text)]));
console.table(providers.map((p) => {
  const good = rows.filter((r) => r.p === p && r.ok);
  const red = good.filter((r) => htmlTok[r.u]).map((r) => 1 - tokens(r.text) / htmlTok[r.u]);
  return { provider: p, pages: `${good.length}/${urls.length}`, median_ms: median(good.map((r) => r.ms)), median_words: median(good.map((r) => words(r.text))), median_tokens: median(good.map((r) => tokens(r.text))), tokens_cut_vs_html: red.length ? `${Math.round(median(red) * 100)}%` : "n/a", boilerplate_lines: `${((median(good.map((r) => boilerplate(r.text))) || 0) * 100).toFixed(1)}%`, usd_per_1k: PRICE[p] };
}));
