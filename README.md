# URL to Markdown benchmark

Benchmark any URL to Markdown extractor on 20 real public pages: docs, news, blogs, online stores, GitHub, Q&A, government pages and PDFs. One script, zero dependencies, Python 3 or Node.js.

It measures what matters when the text goes into an LLM, a RAG index or an agent:

* **Pages read**: how many of the 20 came back with text (PDFs and sites that block plain fetches included)
* **Latency**: median and p90 milliseconds per page
* **Clean output**: median words and tokens, words per token, and tokens cut against the raw HTML
* **Boilerplate lines**: share of lines that are a bare link or a cookie, menu, sign in or legal line
* **Cost per 1,000 pages**

## Results (recorded run, December 3, 2026)

| Provider | Pages read | Median ms | p90 ms | Median words | Median tokens | Tokens cut vs raw HTML | Boilerplate lines | $ per 1K pages |
|---|---|---|---|---|---|---|---|---|
| **SpecStream** `POST /v1/extract` | **20/20** | 1,677 | 6,458 | 1,291 | 2,086 | **97%** | **0.0%** | $0.80 |
| **SpecStream, Firecrawl route** `/firecrawl/v1/scrape` | **20/20** | 1,504 | 6,238 | 1,291 | 2,086 | **97%** | **0.0%** | $0.80 |
| Local HTML to text (stdlib) | 17/20 | 168 | 468 | 1,671 | 2,621 | 94% | 1.4% | compute only |
| Raw HTML | 17/20 | 117 | 401 | 37,980 | 53,389 | 0% | 0.5% | compute only |

SpecStream read every page, including the two PDFs (arXiv and the IRS W9 form) and the Stack Overflow question that answers a plain fetch with HTTP 403. The local baseline got 17 of 20, and on several pages it kept the whole navigation: 15,541 words on apple.com/iphone where SpecStream returned the 866 that describe the product. Per page numbers are in [`results/RESULTS.md`](results/RESULTS.md).

See it without a key or a network call:

```sh
python3 bench_extract.py --offline-sample --per-page
node bench_extract.mjs --offline-sample
```

## Run it yourself

```sh
git clone https://github.com/Specstreamai/url-to-markdown-benchmark
cd url-to-markdown-benchmark
export SPECSTREAM_API_KEY=...   # free account, $2 of credit, no card: https://specstream.ai/signup
python3 bench_extract.py --per-page --out results/my_run.json
```

The full run reads 40 pages through SpecStream, $0.032 of the free credit. Without a key the script still runs the local baselines.

Options:

```text
--providers specstream,firecrawl,local_text,raw_html
--urls my_urls.json        # [{"kind": "docs", "url": "https://..."}]
--limit 5                  # first N pages
--workers 5                # parallel calls
--per-page                 # one row per page
--out run.json             # save the run
```

Node 18 or newer: `SPECSTREAM_API_KEY=... node bench_extract.mjs --limit 5`.

## The providers

| Provider | Call | Price |
|---|---|---|
| `specstream` | `POST https://api.specstream.ai/v1/extract` with `{"urls": ["<url>"], "format": "markdown"}` | $0.80 per 1,000 pages |
| `firecrawl` | `POST https://api.specstream.ai/firecrawl/v1/scrape` with `{"url": "<url>", "formats": ["markdown"]}`: Firecrawl's request and reply, so code written for Firecrawl only changes its base URL | $0.80 per 1,000 pages |
| `local_text` | `urllib` fetch, then the standard library HTML parser with scripts, styles and head dropped | your compute |
| `raw_html` | `urllib` fetch, the HTML as served: the token baseline | your compute |

One extract call takes up to 20 URLs or PDFs, returns Markdown, plain text or the main HTML, and can return only the passages that match a `query`. Pages that refuse a plain read are retried as a browser would ask, then in a real browser. Docs: [specstream.ai/extract-api](https://specstream.ai/extract-api). Try a single page in the browser: [specstream.ai/tools/url-to-markdown](https://specstream.ai/tools/url-to-markdown).

To add your own extractor, add a function that takes a URL and returns text, list it in `PRICE_PER_1K`, and call it from `run_one`.

## Use it from an agent

The same reader is the `read_pages` tool of the SpecStream MCP server:

```sh
claude mcp add --transport http specstream "https://api.specstream.ai/mcp?tools=extract" \
  --header "Authorization: Bearer $SPECSTREAM_API_KEY"
```

Configs for Cursor, Windsurf, Cline, Codex, OpenCode, VS Code and Claude Desktop: [Specstreamai/mcp-web-data-starter](https://github.com/Specstreamai/mcp-web-data-starter).

## Method notes

* Tokens are characters divided by 4, the same rule for every provider.
* Medians are over the pages each provider read, so the local rows leave out the 3 pages they could not read.
* Pages are live, so text and timings move from run to run. The recorded run is kept in `results/sample_run.json` (rows without text).

## Tests

```sh
python3 -m unittest -v
```

## Related data and plans

* Side by side: [SerpApi alternative](https://specstream.ai/alternatives/serpapi), [Exa alternative](https://specstream.ai/alternatives/exa), [Tavily alternative](https://specstream.ai/alternatives/tavily), [Firecrawl alternative](https://specstream.ai/alternatives/firecrawl)
* Open samples with DOIs: [SpecStream tools](https://zenodo.org/records/23904369) and [Open Web Authority 100K](https://zenodo.org/records/24798026)
* API reference, quickstarts and the MCP server: [specstream.ai/docs](https://specstream.ai/docs)
* Every request ready to run in Postman: [SpecStream API collection](https://www.postman.com/specstream-9463290/specstream/collection/b1o0cmn/specstream-api)
* Ready datasets searched in plain words: [dataset finder](https://specstream.ai/tools/dataset-finder)
* Current offers: [specstream.ai/deals](https://specstream.ai/deals)
* Monthly plans: Starter $49, Growth $199 and Scale $499, each fee paid back as API credit; Enterprise from $2,500 a month. Every new account starts with $2 of credit, no card: [specstream.ai/pricing](https://specstream.ai/pricing)

## License

MIT
