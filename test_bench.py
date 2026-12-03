import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import bench_extract as b

HERE = Path(__file__).resolve().parent


class Metrics(unittest.TestCase):
    def test_words_and_tokens(self):
        self.assertEqual(b.words("Hello, world! It's 2026."), 4)
        self.assertEqual(b.tokens("abcd" * 10), 10)
        self.assertEqual(b.tokens(""), 0)

    def test_boilerplate_share(self):
        text = "# Title\n\nA real paragraph about extraction.\n[Home](/)\nAccept all cookies\nPrivacy policy"
        self.assertAlmostEqual(b.boilerplate_lines(text), 3 / 5)
        self.assertEqual(b.boilerplate_lines("Only content here."), 0.0)

    def test_measure_reduction(self):
        m = b.measure("abcd" * 10, html_tokens=100)
        self.assertEqual(m["tokens"], 10)
        self.assertEqual(m["token_reduction_vs_html"], 0.9)
        self.assertIsNone(b.measure("x", None)["token_reduction_vs_html"])


class LocalBaseline(unittest.TestCase):
    def test_html_to_text_drops_scripts_and_styles(self):
        raw = "<html><head><title>t</title><style>p{}</style></head><body><script>var a=1</script><h1>Head</h1><p>Body &amp; more</p></body></html>"
        self.assertEqual(b.html_to_text(raw), "Head\nBody & more")


class Providers(unittest.TestCase):
    def test_specstream_reads_text(self):
        reply = {"data": {"results": [{"url": "u", "status": "ok", "text": "# Hi"}]}}
        with mock.patch.object(b, "_post", return_value=reply) as post:
            self.assertEqual(b.run_specstream("u", "k"), "# Hi")
        post.assert_called_once_with("/v1/extract", {"urls": ["u"], "format": "markdown"}, "k")

    def test_specstream_failed_page_is_a_failure(self):
        reply = {"data": {"results": [{"url": "u", "status": "not_found"}]}}
        with mock.patch.object(b, "_post", return_value=reply):
            row = b.run_one("specstream", "u", "k")
        self.assertFalse(row["ok"])
        self.assertEqual(row["error"], "not_found")

    def test_firecrawl_drop_in_shape(self):
        reply = {"success": True, "data": {"markdown": "# Doc", "metadata": {}}}
        with mock.patch.object(b, "_post", return_value=reply) as post:
            self.assertEqual(b.run_firecrawl("u", "k"), "# Doc")
        post.assert_called_once_with("/firecrawl/v1/scrape", {"url": "u", "formats": ["markdown"]}, "k")


class Summary(unittest.TestCase):
    def test_summary_and_table(self):
        rows = [
            {"provider": "raw_html", "url": "a", "ok": True, "error": None, "ms": 10, "text": "x" * 400},
            {"provider": "specstream", "url": "a", "ok": True, "error": None, "ms": 900, "text": "word " * 20},
            {"provider": "specstream", "url": "b", "ok": False, "error": "x", "ms": 5, "text": ""},
        ]
        s = {r["provider"]: r for r in b.summarize(rows, ["specstream", "raw_html"])}
        self.assertEqual((s["specstream"]["pages_ok"], s["specstream"]["pages"]), (1, 2))
        self.assertEqual(s["specstream"]["median_ms"], 900)
        self.assertEqual(s["specstream"]["token_reduction_vs_html"], 0.75)
        self.assertIn("| specstream | 1/2 | 900 |", b.table(list(s.values())))


class Sample(unittest.TestCase):
    def test_url_set_is_twenty_diverse_pages(self):
        items = json.loads((HERE / "urls.json").read_text())
        self.assertEqual(len(items), 20)
        self.assertGreaterEqual(len({i["kind"] for i in items}), 6)

    def test_offline_sample_prints_recorded_table(self):
        run = json.loads(b.SAMPLE.read_text())
        self.assertEqual(len(run["urls"]), 20)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(b.main(["--offline-sample"]), 0)
        self.assertIn("| specstream | 20/20 |", out.getvalue())

    def test_no_key_skips_paid_rows(self):
        with mock.patch.dict("os.environ", {}, clear=True), mock.patch.object(b, "run_one", side_effect=lambda p, u, k: {"provider": p, "url": u, "ok": True, "error": None, "ms": 1, "text": "hi"}):
            out = io.StringIO()
            with redirect_stdout(out), mock.patch("sys.stderr", io.StringIO()):
                b.main(["--limit", "1"])
        self.assertNotIn("specstream", out.getvalue())
        self.assertIn("local_text", out.getvalue())


if __name__ == "__main__":
    unittest.main()
