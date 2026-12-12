// Builds src/index.ts into the single ES module HA loads (no runtime CDN, Lit bundled):
// ../custom_components/watchfor/frontend/watchfor-card.js, the only frontend file the integration ships.
import { build, context } from "esbuild";
import { readFileSync, statSync, writeFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const integration = join(here, "..", "custom_components", "watchfor");
const manifest = JSON.parse((() => { try { return readFileSync(join(integration, "manifest.json"), "utf8"); } catch { return "{}"; } })());
const pkg = JSON.parse(readFileSync(join(here, "package.json"), "utf8"));
const version = manifest.version || pkg.version;
const outfile = join(integration, "frontend", "watchfor-card.js");

// Minify the CSS inside Lit `css\`…\`` blocks of our own sources (esbuild leaves template literals alone).
function minifyCss(text) {
  return text
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/\s+/g, " ")
    .replace(/\s*([{};,])\s*/g, "$1")
    .replace(/:\s+/g, ":")
    .replace(/;}/g, "}")
    .trim();
}
const cssPlugin = {
  name: "lit-css-minify",
  setup(b) {
    b.onLoad({ filter: /[\\/]src[\\/].*\.ts$/ }, async (args) => {
      const src = readFileSync(args.path, "utf8");
      // CSS blocks: full minify. Everything else: drop line indentation — esbuild already strips code whitespace, so this
      // only shrinks Lit html`` templates (HTML collapses whitespace runs anyway; the newline stays as the separator).
      const out = src
        .replace(/css`([^`$]*)`/g, (_m, body) => `css\`${minifyCss(body)}\``)
        .replace(/\n[ \t]+/g, "\n");
      return { contents: out, loader: "ts" };
    });
  },
};

const options = {
  entryPoints: [join(here, "src", "index.ts")],
  outfile,
  bundle: true,
  format: "esm",
  target: ["es2021", "chrome100", "safari15", "firefox100"],
  minify: !process.argv.includes("--dev"),
  sourcemap: false,
  legalComments: "eof",
  define: { __VERSION__: JSON.stringify(version) },
  logLevel: "warning",
  tsconfig: join(here, "tsconfig.json"),
  plugins: process.argv.includes("--dev") ? [] : [cssPlugin],
};

if (process.argv.includes("--watch")) {
  const ctx = await context(options);
  await ctx.watch();
  console.log("watching…");
} else {
  await build(options);
  const raw = readFileSync(outfile);
  // Pre-compressed sibling: Home Assistant's file responses (aiohttp) send it to browsers that accept gzip.
  // zlib writes no timestamp or name, so the same bundle always gives the same bytes.
  const gz = gzipSync(raw, { level: 9 });
  if (!process.argv.includes("--dev")) writeFileSync(`${outfile}.gz`, gz);
  console.log(`watchfor-card.js ${version}: ${(statSync(outfile).size / 1024).toFixed(1)} KB, ${(gz.length / 1024).toFixed(1)} KB gzipped`);
}
