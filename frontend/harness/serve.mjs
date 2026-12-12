// Minimal static server for the harness (ES modules don't load from file://).
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
// The built card lives in the integration folder, outside the harness root.
const bundle = join(root, "..", "custom_components", "watchfor", "frontend", "watchfor-card.js");
const types = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".svg": "image/svg+xml", ".css": "text/css", ".json": "application/json", ".png": "image/png", ".jpg": "image/jpeg" };

export function serve(port = 0) {
  const server = createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://x");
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
