import { defineConfig } from "vitest/config";
import manifest from "../custom_components/watchfor/manifest.json" with { type: "json" };

// The bundle gets the manifest's version from build.mjs; the tests get the same one.
export default defineConfig({
  define: { __VERSION__: JSON.stringify(manifest.version) },
  test: {
    include: ["test/**/*.test.ts"],
    environment: "node",
  },
});
