// Minimal static server for the harness (ES modules don't load from file://).
import { createServer } from "node:http";
import { readFile, readdir } from "node:fs/promises";
import { createRequire } from "node:module";
import { extname, join, normalize, dirname } from "node:path";
import { fileURLToPath } from "node:url";
// The suites read texts with a no-break space as a plain one (see the file).
import "./plain-text.mjs";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
// The built card lives in the integration folder, outside the harness root.
const bundle = join(root, "..", "custom_components", "watchfor", "frontend", "watchfor-card.js");
const types = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".svg": "image/svg+xml", ".css": "text/css", ".json": "application/json", ".png": "image/png", ".jpg": "image/jpeg" };

// HA draws mdi icons with <ha-icon>; the harness stands in for it with the icons the sources mention.
async function mdiModule() {
  const mdi = createRequire(import.meta.url)("@mdi/js");
  const names = new Set(["mdi:help-circle"]);
  for (const dir of ["src", "harness"]) {
    for (const f of await readdir(join(root, dir))) {
      if (!/\.(ts|js)$/.test(f)) continue;
      for (const m of (await readFile(join(root, dir, f), "utf8")).matchAll(/mdi:[a-z0-9-]+/g)) names.add(m[0]);
    }
  }
  const map = {};
  for (const n of names) {
    const key = "mdi" + n.slice(4).replace(/(^|-)([a-z0-9])/g, (_m, _d, c) => c.toUpperCase());
    if (mdi[key]) map[n] = mdi[key];
  }
  return `export default ${JSON.stringify(map)};`;
}

export function serve(port = 0) {
  const server = createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://x");
    if (url.pathname === "/harness/mdi.js") {
      res.writeHead(200, { "content-type": "text/javascript", "cache-control": "no-store" });
      res.end(await mdiModule());
      return;
    }
    let path = normalize(decodeURIComponent(url.pathname)).replace(/^(\.\.[/\\])+/, "");
    if (path === "/" || path === "") path = "/harness/index.html";
    if (path.startsWith("/local/")) path = `/harness/assets/${path.slice(7)}`;
    const file = path === "/watchfor-card.js" ? bundle : join(root, path);
    if ((file !== bundle && !file.startsWith(root)) || file.includes("node_modules")) {
      res.writeHead(403).end();
      return;
    }
    try {
      const body = await readFile(file);
      res.writeHead(200, { "content-type": types[extname(file)] ?? "application/octet-stream", "cache-control": "no-store" });
      res.end(body);
    } catch {
      res.writeHead(404).end("not found");
    }
  });
  return new Promise((resolve) => server.listen(port, "127.0.0.1", () => resolve(server)));
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const port = Number(process.env.PORT || 5178);
  const s = await serve(port);
  console.log(`harness: http://127.0.0.1:${s.address().port}/`);
}
