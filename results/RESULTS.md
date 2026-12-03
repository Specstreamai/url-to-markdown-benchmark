# Recorded run, 2026-12-03 01:32 UTC

20 public pages, one call per page per provider, 5 at a time. Command: `python3 bench_extract.py --per-page --out results/sample_run.json`. Full rows: `sample_run.json`.

| Provider | Pages read | Median ms | p90 ms | Median words | Median tokens | Words/token | Tokens cut vs raw HTML | Boilerplate lines | $ per 1K pages |
|---|---|---|---|---|---|---|---|---|---|
| specstream | 20/20 | 1677 | 6458 | 1291 | 2086 | 0.633 | 97% | 0.0% | $0.80 |
| firecrawl | 20/20 | 1504 | 6238 | 1291 | 2086 | 0.635 | 97% | 0.0% | $0.80 |
| local_text | 17/20 | 168 | 468 | 1671 | 2621 | 0.634 | 94% | 1.4% | $0.00 |
| raw_html | 17/20 | 117 | 401 | 37980 | 53389 | 0.62 | 0% | 0.5% | $0.00 |

| Page | specstream | firecrawl | local_text | raw_html |
|---|---|---|---|---|
| https://docs.python.org/3/tutorial/classes.html | 5433 words, 1818 ms | 5433 words, 1562 ms | 5859 words, 172 ms | 16933 words, 142 ms |
| https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/404 | 379 words, 981 ms | 379 words, 1308 ms | 1829 words, 86 ms | 29040 words, 14 ms |
| https://react.dev/learn | 2272 words, 505 ms | 2272 words, 372 ms | 2152 words, 84 ms | 42537 words, 34 ms |
| https://docs.github.com/en/get-started/start-your-journey/about-github-and-git | 670 words, 614 ms | 564 words, 13017 ms | 1109 words, 408 ms | 26998 words, 280 ms |
| https://en.wikipedia.org/wiki/Web_scraping | 4397 words, 1453 ms | 4397 words, 1352 ms | 4896 words, 168 ms | 38439 words, 117 ms |
| https://www.bbc.com/news/technology | 715 words, 502 ms | 715 words, 685 ms | 1785 words, 114 ms | 75025 words, 59 ms |
| https://www.theguardian.com/technology | 1922 words, 3831 ms | 1922 words, 3756 ms | 1226 words, 245 ms | 111580 words, 197 ms |
| https://news.ycombinator.com/ | 590 words, 6458 ms | 590 words, 6238 ms | 621 words, 952 ms | 5318 words, 888 ms |
| https://blog.cloudflare.com/ | 3777 words, 374 ms | 3777 words, 942 ms | 1264 words, 85 ms | 37980 words, 34 ms |
| https://simonwillison.net/ | 4077 words, 1994 ms | 4077 words, 1447 ms | 5026 words, 56 ms | 16185 words, 42 ms |
| https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html | 217 words, 2565 ms | 217 words, 3064 ms | 248 words, 371 ms | 1080 words, 419 ms |
| https://www.ikea.com/us/en/p/billy-bookcase-white-00263850/ | 1156 words, 4659 ms | 1156 words, 2794 ms | 2804 words, 468 ms | 173221 words, 362 ms |
| https://www.apple.com/iphone/ | 866 words, 987 ms | 866 words, 1131 ms | 15541 words, 139 ms | 65203 words, 35 ms |
| https://github.com/python/cpython | 1426 words, 1988 ms | 1426 words, 1725 ms | 1671 words, 475 ms | 63078 words, 401 ms |
| https://github.com/microsoft/vscode/blob/main/README.md | 982 words, 782 ms | 982 words, 576 ms | 964 words, 361 ms | 41377 words, 31 ms |
| https://pypi.org/project/requests/ | 446 words, 1536 ms | 446 words, 600 ms | 35 words, 112 ms | 307 words, 141 ms |
| https://stackoverflow.com/questions/11227809/why-is-processing-a-sorted-array-faster-than-processing-an-unsorted-array | 10235 words, 5266 ms | 10235 words, 3943 ms | failed (HTTP 403) | failed (HTTP 403) |
| https://www.gov.uk/browse/tax | 122 words, 626 ms | 122 words, 397 ms | 548 words, 130 ms | 9606 words, 113 ms |
| https://arxiv.org/pdf/1706.03762 | 6458 words, 11160 ms | 6458 words, 9406 ms | failed (not HTML (application/pdf)) | failed (not HTML (application/pdf)) |
| https://www.irs.gov/pub/irs-pdf/fw9.pdf | 6498 words, 7536 ms | 6498 words, 4914 ms | failed (not HTML (application/pdf)) | failed (not HTML (application/pdf)) |
