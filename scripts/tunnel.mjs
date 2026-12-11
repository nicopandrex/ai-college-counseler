// Opens a free Cloudflare quick tunnel to the local web app and prints its public link.
// Used by `npm run share`. The link changes every time this starts.
import { spawn } from "node:child_process";
import { existsSync, writeFileSync } from "node:fs";

const PORT = process.env.PORT_WEB ?? "3000";
const INSTALLED = [
  "C:\\Program Files (x86)\\cloudflared\\cloudflared.exe",
  "C:\\Program Files\\cloudflared\\cloudflared.exe",
];
const binary = INSTALLED.find((p) => existsSync(p)) ?? "cloudflared";

const child = spawn(binary, ["tunnel", "--no-autoupdate", "--url", `http://localhost:${PORT}`], {
  stdio: ["ignore", "pipe", "pipe"],
});

let shown = false;
function scan(chunk) {
  const match = String(chunk).match(/https:\/\/[a-z0-9-]+\.trycloudflare\.com/);
  if (!match || shown) return;
  shown = true;
  writeFileSync("share-link.txt", match[0] + "\n");
  const bar = "=".repeat(match[0].length + 8);
  console.log(`\n${bar}\n    ${match[0]}\n${bar}`);
  console.log("Public link is live (also saved to share-link.txt). It may take ~30s to start working.\n");
}
child.stdout.on("data", scan);
child.stderr.on("data", (chunk) => {
  scan(chunk);
  if (/ERR|error/i.test(String(chunk)) && !/heartbeat/i.test(String(chunk))) process.stderr.write(chunk);
});
child.on("error", () => {
  console.error("cloudflared not found. Install it with: winget install Cloudflare.cloudflared");
  process.exit(1);
});
child.on("exit", (code) => process.exit(code ?? 1));
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => child.kill());
