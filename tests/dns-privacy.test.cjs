const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const context = vm.createContext({ console: { log() {} } });
vm.runInContext(fs.readFileSync(path.join(__dirname, "../clash-verge-global.js"), "utf8"), context);
const apply = (config, name = "3xui") => JSON.parse(JSON.stringify(
  context.main(JSON.parse(JSON.stringify(config)), name)
));
function fixture() {
  return {
    "proxy-groups": [{ name: "PROXY" }, { name: "AI服务" }],
    "rule-providers": Object.fromEntries(
      ["ai-priority", "anthropic", "category-ai-!cn"].map(name =>
        [name, { type: "inline", behavior: "classical", payload: ["DOMAIN,example.com"] }])
    ),
    rules: ["RULE-SET,ai-priority,AI服务", "MATCH,漏网之鱼"],
    tun: { enable: false, device: "utun1024", stack: "gvisor" }
  };
}

test("removes inherited plaintext DNS, system fallback and direct policies", () => {
  const config = fixture();
  config.dns = {
    "default-nameserver": ["system"],
    nameserver: ["223.5.5.5"],
    fallback: ["system"],
    "direct-nameserver": ["119.29.29.29"],
    "nameserver-policy": { "+.com": "system" },
    "proxy-server-nameserver-policy": { "+.com": "223.5.5.5" }
  };
  const { dns } = apply(config);
  assert.equal(dns.listen, "127.0.0.1:1053");
  assert.equal(dns["enhanced-mode"], "fake-ip");
  assert.equal(dns.ipv6, false);
  assert.equal(dns["prefer-h3"], false);
  assert.deepEqual(dns.fallback, []);
  assert.equal(dns["proxy-server-nameserver-policy"], undefined);
  for (const key of ["default-nameserver", "proxy-server-nameserver", "nameserver", "direct-nameserver"]) {
    assert.ok(dns[key].length > 0);
    for (const url of dns[key]) assert.match(url, /^https:\/\/\d+\.\d+\.\d+\.\d+\/dns-query(?:#(?:DIRECT|PROXY))?$/);
  }
  for (const url of dns.nameserver) assert.ok(url.endsWith("#PROXY"));
  // DIRECT downloads need local CDN answers while AI keeps its proxy DNS.
  assert.deepEqual(dns["direct-nameserver"], [
    "https://223.5.5.5/dns-query#DIRECT",
    "https://1.12.12.12/dns-query#DIRECT"
  ]);
  assert.equal(dns["direct-nameserver-follow-policy"], true);
  for (const list of Object.values(dns["nameserver-policy"])) {
    for (const url of list) assert.ok(url.endsWith("#AI服务"));
  }
});

test("keeps TUN switch and device while enforcing UDP/TCP DNS capture", () => {
  const config = apply(fixture());
  assert.equal(config.tun.enable, false);
  assert.equal(config.tun.device, "utun1024");
  assert.equal(config.tun.stack, "gvisor");
  assert.equal(config.tun["strict-route"], true);
  assert.deepEqual(config.tun["dns-hijack"], ["any:53", "tcp://any:53"]);
  assert.equal(config.ipv6, false);
});

test("reapplying does not duplicate routing and DNS configuration", () => {
  const once = apply(fixture());
  assert.deepEqual(apply(once), once);
  assert.equal(once.rules.at(-1), "MATCH,漏网之鱼");
});

test("does not reference absent rule providers in another AI subscription", () => {
  const config = fixture();
  delete config["rule-providers"];
  assert.deepEqual(apply(config, "another-profile").dns["nameserver-policy"], {});
});

test("leaves unrelated subscriptions unchanged and refuses missing proxy group", () => {
  const unrelated = { dns: { nameserver: ["system"] }, rules: ["MATCH,DIRECT"] };
  assert.deepEqual(apply(unrelated), unrelated);
  const config = fixture();
  config["proxy-groups"] = [{ name: "AI服务" }];
  assert.throws(() => apply(config), /缺少 PROXY/);
});
