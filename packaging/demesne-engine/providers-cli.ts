// demesne-providers: the harness's Settings › Providers, for the OS.
// Built inside the pinned demesne-cli checkout (scripts/build-engine.sh copies
// it to apps/desktop/workspace/ so it uses the harness's own ProviderAccounts),
// so signing in here is the same code as in the Demesne app.
//
//   demesne-providers list                  JSON list of providers and their state
//   demesne-providers signin <key>          browser sign-in (Codex, ChatGPT, OpenRouter)
//   demesne-providers signout <key>
//   demesne-providers anthropic <api-key>   save an Anthropic key (read from stdin when "-")
//
// After a change it asks the running engine to reload its providers.
import { spawn } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { homedir } from "node:os";
import { loadConfig, userConfigPath } from "@demesne/config";
import { ProviderAccounts } from "./providers.ts";
import { anthropicSettings } from "./anthropic-settings.ts";

const configPath = process.env.DEMESNE_CONFIG_FILE || userConfigPath();
const { config } = loadConfig({ userConfigPath: configPath, includeProject: false, env: process.env });
const dataDirectory = config.dataDir || join(homedir(), ".demesne");
const server = process.env.DEMESNE_SERVER || "http://127.0.0.1:7337";

function open(url: string): Promise<void> {
  // xdg-open hands the sign-in page to the default browser on the desktop.
  console.error(`Opening ${url}`);
  const child = spawn("xdg-open", [url], { stdio: "ignore", detached: true });
  child.on("error", () => console.error("Could not open a browser; open the address above."));
  child.unref();
  return Promise.resolve();
}

async function reload() {
  const tokenFile = join(dataDirectory, "daemon.token");
  if (!existsSync(tokenFile)) return;
  const token = readFileSync(tokenFile, "utf8").trim();
  await fetch(`${server}/v1/providers/reload`, { method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, body: "{}" }).catch(() => {});
}

async function active(): Promise<string> {
  try {
    const token = readFileSync(join(dataDirectory, "daemon.token"), "utf8").trim();
    const status = await (await fetch(`${server}/v1/status`, { headers: { Authorization: `Bearer ${token}` } })).json() as { provider?: string };
    return status.provider ?? "";
  } catch { return ""; }
}

const accounts = new ProviderAccounts({ configPath, dataDirectory, open });
const [command, key, value] = process.argv.slice(2);
try {
  if (command === "list") {
    console.log(JSON.stringify(await accounts.list(await active())));
  } else if (command === "signin" && key) {
    process.on("SIGTERM", () => { accounts.cancel(); process.exit(130); });
    console.log(JSON.stringify(await accounts.signIn(key)));
    await reload();
  } else if (command === "signout" && key) {
    console.log(JSON.stringify(await accounts.signOut(key)));
    await reload();
  } else if (command === "anthropic" && key) {
    const apiKey = key === "-" ? (await Bun.stdin.text()).trim() : key;
    const { models } = await anthropicSettings(configPath, { apiKey }, false, AbortSignal.timeout(30000)) as { models: { id: string }[] };
    const model = value && models.some(m => m.id === value) ? value : models[0].id;
    const entry = (await accounts.list("")).find(e => e.kind === "anthropic");
    const result = await anthropicSettings(configPath, { apiKey, model, key: entry?.key ?? "new:anthropic", remember: true }, true, AbortSignal.timeout(30000));
    console.log(JSON.stringify({ label: "Anthropic", model, ...(result as object) }));
    await reload();
  } else {
    console.error("usage: demesne-providers list | signin <key> | signout <key> | anthropic <api-key|->");
    process.exit(2);
  }
  process.exit(0);
} catch (error) {
  console.error(error instanceof Error ? error.message : String(error));
  process.exit(1);
}
