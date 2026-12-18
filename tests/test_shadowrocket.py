from pathlib import Path
from runpy import run_path
from types import SimpleNamespace
import unittest

import yaml


generator = run_path(str(Path(__file__).resolve().parents[1] / "update-shadowrocket.py"))
refresh_config = generator["refresh_config"]
pin_sources = generator["pin_strict_sources"]
begin = generator["BEGIN"]
end = generator["END"]


class RefreshShadowrocketTest(unittest.TestCase):
    def setUp(self):
        self.sources = SimpleNamespace(geosite_commit="a" * 40, clash_commit="b" * 40, meta_commit="c" * 40)
        self.config = (f"[General]\nipv6 = false\n\n[Proxy Group]\nold = select,PROXY"
                       f"\n\n[Rule]\n# local rule\n{begin}\nFINAL,REJECT\n{end}\n# end of config\n")
        self.template = {
            "proxy-groups": [
                {"name": "PROXY", "type": "fallback", "proxies": ["REJECT"], "include-all-proxies": True,
                 "empty-fallback": "REJECT", "exclude-type": "Direct", "interval": 3600,
                 "timeout": 3000, "url": "https://test.example/204"},
                {"name": "Sample AI", "type": "select", "proxies": ["PROXY", "DIRECT"]},
            ],
            "rule-providers": {"new-ai": {"behavior": "classical"}, "new-direct": {"behavior": "domain"},
                               "new-ip": {"behavior": "ipcidr"}},
            "rules": ["PROCESS-NAME,ChatGPT,Sample AI", "RULE-SET,new-ai,Sample AI", "RULE-SET,new-ai,REJECT",
                      "RULE-SET,new-direct,DIRECT", "RULE-SET,new-ip,DIRECT,no-resolve",
                      "MATCH,PROXY", "MATCH,REJECT"],
        }
        self.payloads = {
            "new-ai": ["DOMAIN,service.test", "PROCESS-PATH-WILDCARD,*/AI.app/*", "DOMAIN-SUFFIX,ai.test"],
            "new-direct": ["+.service.test", "+.api.ai.test"],
            "new-ip": ["2001:db8::/32"],
        }

    def test_inherits_groups_and_applies_template_rule_order(self):
        result = refresh_config(self.config, self.template, self.payloads, self.sources)

        self.assertEqual(result.split("[Proxy Group]")[0], self.config.split("[Proxy Group]")[0])
        self.assertEqual(result.split(end)[1], self.config.split(end)[1])
        self.assertIn("Sample AI = select,代理节点,DIRECT,policy-select-name=代理节点", result)
        self.assertIn("interval=3600,timeout=3,url=https://test.example/204", result)
        self.assertIn("DOMAIN,service.test,Sample AI\nDOMAIN-SUFFIX,ai.test,Sample AI", result)
        self.assertIn("DOMAIN-WILDCARD,*.service.test,DIRECT", result)
        self.assertNotIn("DOMAIN-SUFFIX,api.ai.test,DIRECT", result)
        self.assertNotIn("PROCESS-", result)
        self.assertNotIn("service.test,REJECT", result)
        self.assertIn("IP-CIDR6,2001:db8::/32,DIRECT,no-resolve", result)
        self.assertIn(f"FINAL,代理节点\n{end}", result)
        self.assertEqual(refresh_config(result, self.template, self.payloads, self.sources), result)

    def test_reordering_and_changing_fallback_affects_generated_rules(self):
        self.template["rules"] = ["RULE-SET,new-direct,DIRECT", "RULE-SET,new-ai,Sample AI", "MATCH,DIRECT"]

        result = refresh_config(self.config, self.template, self.payloads, self.sources)

        self.assertIn("DOMAIN-SUFFIX,service.test,DIRECT", result)
        self.assertNotIn("DOMAIN,service.test,Sample AI", result)
        self.assertIn(f"FINAL,DIRECT\n{end}", result)

    def test_webkit_process_constraints_do_not_become_global_domains(self):
        expected = refresh_config(self.config, self.template, self.payloads, self.sources)
        strict = yaml.safe_load((generator["ROOT"] / "mihomo-ai-strict.yaml").read_text(encoding="utf-8"))
        payload = strict["rule-providers"]["mac-ai-processes"]["payload"]
        self.assertTrue(any("com.apple.WebKit.Networking" in row for row in payload))
        self.payloads["new-ai"].extend(payload)
        self.assertEqual(refresh_config(self.config, self.template, self.payloads, self.sources), expected)

    def test_process_or_domain_still_fails_as_unsupported(self):
        self.payloads["new-ai"].append("OR,((PROCESS-NAME,Sample),(DOMAIN,example.org))")
        with self.assertRaisesRegex(ValueError, "unsupported rule"):
            refresh_config(self.config, self.template, self.payloads, self.sources)

    def test_missing_rules_fail_instead_of_erasing_generated_rules(self):
        self.payloads["new-ai"] = []

        with self.assertRaisesRegex(ValueError, "missing or invalid rules in new-ai"):
            refresh_config(self.config, self.template, self.payloads, self.sources)

    def test_missing_generated_boundary_fails(self):
        with self.assertRaisesRegex(ValueError, "missing or duplicate"):
            refresh_config(self.config.replace(end, ""), self.template, self.payloads, self.sources)

    def test_same_pinned_urls_are_written_to_the_template(self):
        source = (
            f"# GeoSite source commit: {self.sources.geosite_commit}\n"
            "# Clash rule source commit: previous\n# MetaCubeX source commit: previous\n"
            "rule-providers:\n"
            "  sample-clash:\n"
            "    type: http\n"
            "    url: 'https://cdn.jsdelivr.net/gh/Loyalsoldier/clash-rules@release/apple.txt' # Keep comment\n"
            "  sample-meta:\n"
            "    type: http\n"
            "    url: https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geosite/google.mrs\n"
            "  generated-ai:\n"
            "    type: http\n"
            "    url: https://raw.githubusercontent.com/dwx5984/more-rules/refs/heads/main/ruleset/overseas-ai.yaml\n"
        )
        result = pin_sources(source, yaml.safe_load(source), self.sources)
        urls = {name: provider["url"] for name, provider in yaml.safe_load(result)["rule-providers"].items()}
        self.assertEqual(urls["sample-clash"], "https://cdn.jsdelivr.net/gh/Loyalsoldier/clash-rules@"
                         f"{self.sources.clash_commit}/apple.txt")
        self.assertEqual(urls["sample-meta"], "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/"
                         f"{self.sources.meta_commit}/geo/geosite/google.mrs")
        self.assertIn("/refs/heads/main/", urls["generated-ai"])
        self.assertIn("' # Keep comment", result)
        self.assertEqual(pin_sources(result, yaml.safe_load(result), self.sources), result)
