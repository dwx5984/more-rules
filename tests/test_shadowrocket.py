from pathlib import Path
from runpy import run_path
from types import SimpleNamespace
import unittest


generator = run_path(str(Path(__file__).resolve().parents[1] / "update-shadowrocket.py"))
refresh_config = generator["refresh_config"]
routing = generator["ROUTING"]
begin = generator["BEGIN"]
end = generator["END"]


class RefreshShadowrocketTest(unittest.TestCase):
    def setUp(self):
        self.sources = SimpleNamespace(geosite_commit="a" * 40, clash_commit="b" * 40, meta_commit="c" * 40)
        self.config = (
            "[General]\nipv6 = false\n\n[Proxy Group]\n"
            + "".join(f"{name} = select,PROXY\n" for name in sorted({policy for _, _, policy in routing} - {"DIRECT"}))
            + f"\n[Rule]\n# local rule\n{begin}\nFINAL,REJECT\n{end}\n# end of config\n"
        )
        examples = {
            "classical": lambda name: f"DOMAIN,{name}.test",
            "domain": lambda name: f"+.{name}.test",
            "ipcidr": lambda name: "10.0.0.0/8" if name == "lancidr" else "2001:db8::/32",
        }
        self.payloads = {name: [examples[kind](name)] for kind, name, _ in routing if kind is not None}

    def test_rerender_preserves_config_and_keeps_ai_ahead_of_direct(self):
        self.payloads["overseas-ai"] += ["DOMAIN,service.test", "DOMAIN-SUFFIX,ai.test"]
        self.payloads["direct"] += ["+.service.test", "+.api.ai.test"]

        result = refresh_config(self.config, self.payloads, self.sources)

        self.assertEqual(result.split(begin)[0], self.config.split(begin)[0])
        self.assertEqual(result.split(end)[1], self.config.split(end)[1])
        self.assertLess(result.index("DOMAIN,service.test,AI服务"),
                        result.index("DOMAIN-WILDCARD,*.service.test,DIRECT"))
        self.assertNotIn("DOMAIN-SUFFIX,api.ai.test,DIRECT", result)
        self.assertIn("IP-CIDR6,2001:db8::/32,DIRECT,no-resolve", result)
        self.assertIn(f"FINAL,代理节点\n{end}", result)
        self.assertIn(f"# MetaCubeX GeoSite {self.sources.meta_commit}", result)
        self.assertEqual(refresh_config(result, self.payloads, self.sources), result)

    def test_empty_upstream_fails_instead_of_erasing_its_rules(self):
        self.payloads["metacubex-google"] = []

        with self.assertRaisesRegex(ValueError, "missing or invalid rules in metacubex-google"):
            refresh_config(self.config, self.payloads, self.sources)

    def test_missing_generated_boundary_fails(self):
        with self.assertRaisesRegex(ValueError, "missing or duplicate"):
            refresh_config(self.config.replace(end, ""), self.payloads, self.sources)
