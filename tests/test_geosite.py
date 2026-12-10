from io import BytesIO
from pathlib import Path
from runpy import run_path
import unittest
from unittest.mock import patch
from urllib.error import URLError


generator = run_path(str(Path(__file__).resolve().parents[1] / "update-geosite.py"))
filter_ai_rules = generator["filter_ai_rules"]
parse_ai_source = generator["parse_ai_source"]
generate_ai_config = generator["generate_ai_config"]


class FilterAiRulesTest(unittest.TestCase):
    def test_excludes_known_international_domains_and_subdomains(self):
        kept = [
            "DOMAIN-SUFFIX,meta.ai",
            "DOMAIN-SUFFIX,opencode.ai",
            "DOMAIN-SUFFIX,grok.com",
            "DOMAIN-SUFFIX,notkimi.ai",
            r"DOMAIN-REGEX,^chatgpt-\d+\.example\.com$",
        ]
        rules = ["DOMAIN-SUFFIX,kimi.ai", "DOMAIN,api.MINIMAX.io", "DOMAIN-SUFFIX,qwen.ai"] + kept

        self.assertEqual(list(filter_ai_rules(rules, {})), kept)

    def test_excludes_new_domains_from_upstream_categories(self):
        categories = {
            "bytedance-ai-!cn": ["DOMAIN-SUFFIX,new-product.example"],
            "category-ai-cn": ["DOMAIN,domestic.shared.example"],
        }
        kept = ["DOMAIN,global.shared.example", "DOMAIN-SUFFIX,claude.ai"]
        rules = ["DOMAIN,api.new-product.example", "DOMAIN,domestic.shared.example"] + kept

        self.assertEqual(list(filter_ai_rules(rules, categories)), kept)

    def test_rejects_parent_suffix_that_would_restore_an_excluded_domain(self):
        categories = {"category-ai-cn": ["DOMAIN,domestic.shared.example"]}
        rules = ["DOMAIN-SUFFIX,shared.example", "DOMAIN,global.shared.example"]

        self.assertEqual(list(filter_ai_rules(rules, categories)), ["DOMAIN,global.shared.example"])


class GenerateAiConfigTest(unittest.TestCase):
    def test_normalizes_rules_and_preserves_regular_routes(self):
        content = """payload:
  - 'DOMAIN-SUFFIX , New-AI.example.' # product
  - DOMAIN-SUFFIX,googleapis.com
  - DOMAIN-SUFFIX,youtube.com
  - DOMAIN-SUFFIX,daily-cloudcode-pa.sandbox.googleapis.com
  - DOMAIN-KEYWORD,ai
  - IP-CIDR,192.0.2.0/24
other:
  - '+.ignored.example'
"""

        self.assertEqual(parse_ai_source("ai.yaml", content), {
            "DOMAIN-SUFFIX,new-ai.example",
            "DOMAIN,daily-cloudcode-pa.sandbox.googleapis.com",
        })

    def test_merges_sources_and_skips_download_and_parse_failures(self):
        sources = ("good.list", "unavailable.list", "invalid.yaml")

        def fetch(url, **kwargs):
            if url.endswith("unavailable.list"):
                raise URLError("unavailable")
            if url.endswith("invalid.yaml"):
                return BytesIO(b"<html>unexpected HTML</html>")
            return BytesIO(b"+.example.ai\nDOMAIN,api.example.ai\nDOMAIN-SUFFIX,kimi.ai\n")

        categories = {"category-ai-!cn": ["DOMAIN,claude.ai", "DOMAIN,api.example.ai"]}
        with patch.dict(generate_ai_config.__globals__, {"AI_SOURCES": sources, "urlopen": fetch}):
            output = generate_ai_config(categories, "a" * 40)

        self.assertIn('"DOMAIN,claude.ai"', output)
        self.assertIn('"DOMAIN-SUFFIX,example.ai"', output)
        self.assertNotIn("api.example.ai", output)
        self.assertNotIn("kimi.ai", output)
        self.assertNotIn("unavailable.list", output)
        self.assertNotIn("invalid.yaml", output)
