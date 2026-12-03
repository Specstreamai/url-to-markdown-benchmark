#!/usr/bin/env python3
"""Benchmark URL to Markdown extraction: latency, clean output and cost per 1,000 pages.

Zero dependencies (Python 3.9+ standard library). Providers:

  specstream   POST https://api.specstream.ai/v1/extract              ($0.80 per 1,000 pages)
  firecrawl    POST https://api.specstream.ai/firecrawl/v1/scrape     (Firecrawl drop-in, same key, same price)
  local_text   urllib fetch + HTML to text with the standard library  (no service, no cost)
  raw_html     urllib fetch, the page's HTML as is                     (what an agent reads with no extractor)

Run:
  export SPECSTREAM_API_KEY=...        # free account at https://specstream.ai/signup, $2 credit, no card
  python3 bench_extract.py             # all 20 pages, every provider
  python3 bench_extract.py --offline-sample   # print the recorded run in results/, no network
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import html
import json
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = os.environ.get("SPECSTREAM_API_URL", "https://api.specstream.ai").rstrip("/")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
TIMEOUT = 60
PRICE_PER_1K = {"specstream": 0.80, "firecrawl": 0.80, "local_text": 0.0, "raw_html": 0.0}
PROVIDERS = tuple(PRICE_PER_1K)
SAMPLE = HERE / "results" / "sample_run.json"

WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)
LINK_ONLY = re.compile(r"^\s*(?:[-*+]\s*)?\[[^\]]*\]\([^)]*\)\s*$")
BOILERPLATE = re.compile(
    r"\b(cookie|cookies|sign in|log in|subscribe|newsletter|privacy policy|terms of (use|service)|"
    r"all rights reserved|skip to (main )?content|accept all|menu)\b",
    re.I,
)


# ---------- metrics ----------

def words(text: str) -> int:
    return len(WORD.findall(text or ""))


def tokens(text: str) -> int:
    """Approximate LLM tokens: about 4 characters per token for English text and markup."""
    return (len(text or "") + 3) // 4


def boilerplate_lines(text: str) -> float:
    """Share of non empty lines that are a bare link or a short nav/legal/cookie phrase. Lower is cleaner."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    if not lines:
        return 0.0
    noisy = 0
    for ln in lines:
        if LINK_ONLY.match(ln):
            noisy += 1
        elif len(ln) < 80 and BOILERPLATE.search(ln):
            noisy += 1
    return noisy / len(lines)


def measure(text: str, html_tokens: int | None) -> dict:
    t = tokens(text)
    return {
        "words": words(text),
        "tokens": t,
        "words_per_token": round(words(text) / t, 3) if t else 0.0,
        "token_reduction_vs_html": round(1 - t / html_tokens, 3) if html_tokens and t else None,
        "boilerplate_line_share": round(boilerplate_lines(text), 3),
    }


# ---------- local baselines ----------

class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "template", "head"}
    BLOCK = {"p", "div", "section", "article", "li", "tr", "br", "h1", "h2", "h3", "h4", "h5", "h6", "pre", "table", "ul", "ol"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_to_text(raw: str) -> str:
    p = _Text()
    p.feed(raw)
    lines = (re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in "".join(p.out).splitlines())
    return "\n".join(ln for ln in lines if ln)


def fetch(url: str) -> tuple[str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        ctype = r.headers.get("content-type", "")
        body = r.read()
    if "html" not in ctype and not body.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
        raise ValueError(f"not HTML ({ctype or 'unknown type'})")
    return body.decode(r.headers.get_content_charset() or "utf-8", "replace"), ctype


# ---------- SpecStream ----------

def _post(path: str, body: dict, key: str) -> dict:
    req = urllib.request.Request(
        API + path,
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "url-to-markdown-benchmark/1.0"},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT + 30) as r:
        return json.load(r)


def run_specstream(url: str, key: str) -> str:
    data = _post("/v1/extract", {"urls": [url], "format": "markdown"}, key)["data"]
    res = data["results"][0]
    if res.get("status") != "ok":
        raise RuntimeError(res.get("status") or "failed")
    return res.get("text") or ""


def run_firecrawl(url: str, key: str) -> str:
    out = _post("/firecrawl/v1/scrape", {"url": url, "formats": ["markdown"]}, key)
    if not out.get("success"):
        raise RuntimeError(str(out.get("error") or "failed"))
    return out["data"].get("markdown") or ""


# ---------- runner ----------

def run_one(provider: str, url: str, key: str | None) -> dict:
    t0 = time.perf_counter()
    try:
        if provider == "specstream":
            text = run_specstream(url, key)
        elif provider == "firecrawl":
            text = run_firecrawl(url, key)
        else:
            raw, _ = fetch(url)
            text = raw if provider == "raw_html" else html_to_text(raw)
        ok, err = bool(text.strip()), None
    except (urllib.error.URLError, OSError, ValueError, RuntimeError, KeyError, json.JSONDecodeError) as e:
        text, ok, err = "", False, (f"HTTP {e.code}" if isinstance(e, urllib.error.HTTPError) else str(e)[:120])
    return {"provider": provider, "url": url, "ok": ok, "error": err, "ms": round((time.perf_counter() - t0) * 1000), "text": text}


def pct(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, max(0, round(q * (len(s) - 1))))]


def summarize(rows: list[dict], providers: list[str]) -> list[dict]:
    html_tokens = {r["url"]: tokens(r["text"]) for r in rows if r["provider"] == "raw_html" and r["ok"]}
    out = []
    for p in providers:
        mine = [r for r in rows if r["provider"] == p]
        good = [r for r in mine if r["ok"]]
        ms = [r["ms"] for r in good]
        ms_list = [measure(r["text"], html_tokens.get(r["url"])) for r in good]
        red = [m["token_reduction_vs_html"] for m in ms_list if m["token_reduction_vs_html"] is not None]
        out.append({
            "provider": p,
            "pages_ok": len(good),
            "pages": len(mine),
            "median_ms": round(statistics.median(ms)) if ms else None,
            "p90_ms": round(pct(ms, 0.9)) if ms else None,
            "median_words": round(statistics.median([m["words"] for m in ms_list])) if ms_list else 0,
            "median_tokens": round(statistics.median([m["tokens"] for m in ms_list])) if ms_list else 0,
            "words_per_token": round(statistics.median([m["words_per_token"] for m in ms_list]), 3) if ms_list else 0,
            "token_reduction_vs_html": round(statistics.median(red), 3) if red else None,
            "boilerplate_line_share": round(statistics.median([m["boilerplate_line_share"] for m in ms_list]), 3) if ms_list else 0,
            "usd_per_1k_pages": PRICE_PER_1K[p],
        })
    return out


def table(summary: list[dict]) -> str:
    head = "| Provider | Pages read | Median ms | p90 ms | Median words | Median tokens | Words/token | Tokens cut vs raw HTML | Boilerplate lines | $ per 1K pages |"
    sep = "|" + "---|" * 10
    lines = [head, sep]
    for s in summary:
        red = "n/a" if s["token_reduction_vs_html"] is None else f"{s['token_reduction_vs_html']:.0%}"
        lines.append(
            f"| {s['provider']} | {s['pages_ok']}/{s['pages']} | {s['median_ms'] if s['median_ms'] is not None else 'n/a'} | "
            f"{s['p90_ms'] if s['p90_ms'] is not None else 'n/a'} | {s['median_words']} | {s['median_tokens']} | "
            f"{s['words_per_token']} | {red} | {s['boilerplate_line_share']:.1%} | ${s['usd_per_1k_pages']:.2f} |"
        )
    return "\n".join(lines)


def per_page(rows: list[dict], providers: list[str], urls: list[str]) -> str:
    lines = ["| Page | " + " | ".join(providers) + " |", "|" + "---|" * (len(providers) + 1)]
    idx = {(r["provider"], r["url"]): r for r in rows}
    for u in urls:
        cells = []
        for p in providers:
            r = idx.get((p, u))
            cells.append("n/a" if r is None else (f"{words(r['text'])} words, {r['ms']} ms" if r["ok"] else f"failed ({r['error']})"))
        lines.append(f"| {u} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def load_urls(path: Path) -> list[str]:
    return [item["url"] for item in json.loads(path.read_text())]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--providers", default=",".join(PROVIDERS), help="comma separated: " + ",".join(PROVIDERS))
    ap.add_argument("--urls", type=Path, default=HERE / "urls.json")
    ap.add_argument("--limit", type=int, default=0, help="only the first N pages")
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--out", type=Path, help="write the full run (texts included) as JSON")
    ap.add_argument("--offline-sample", action="store_true", help="print the recorded run, no network")
    ap.add_argument("--per-page", action="store_true", help="also print one row per page")
    a = ap.parse_args(argv)

    if a.offline_sample:
        run = json.loads(SAMPLE.read_text())
        print(f"Recorded run: {run['recorded_at']} ({len(run['urls'])} pages)\n")
        print(table(run["summary"]))
        if a.per_page:
            print("\n" + per_page(run["rows"], [s["provider"] for s in run["summary"]], run["urls"]))
        return 0

    providers = [p.strip() for p in a.providers.split(",") if p.strip()]
    bad = [p for p in providers if p not in PROVIDERS]
    if bad:
        ap.error(f"unknown provider: {', '.join(bad)}")
    key = os.environ.get("SPECSTREAM_API_KEY")
    if not key and os.environ.get("SPECSTREAM_KEY_FILE"):
        key = Path(os.environ["SPECSTREAM_KEY_FILE"]).expanduser().read_text().strip()
    if not key and {"specstream", "firecrawl"} & set(providers):
        print("SPECSTREAM_API_KEY is not set, so the SpecStream rows are skipped. "
              "Get a key with $2 free credit at https://specstream.ai/signup", file=sys.stderr)
        providers = [p for p in providers if p not in ("specstream", "firecrawl")]
    if "raw_html" not in providers:
        providers.append("raw_html")  # the token baseline every reduction is measured against

    urls = load_urls(a.urls)[: a.limit or None]
    jobs = [(p, u) for u in urls for p in providers]
    with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
        rows = list(ex.map(lambda j: run_one(j[0], j[1], key), jobs))
    summary = summarize(rows, providers)
    print(table(summary))
    if a.per_page:
        print("\n" + per_page(rows, providers, urls))
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps({
            "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "urls": urls,
            "summary": summary,
            "rows": [{k: v for k, v in r.items() if k != "text"} | {"words": words(r["text"]), "tokens": tokens(r["text"])} for r in rows],
        }, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
