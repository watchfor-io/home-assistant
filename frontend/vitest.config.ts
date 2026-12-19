import { defineConfig } from "vitest/config";
import manifest from "../custom_components/watchfor/manifest.json" with { type: "json" };

// The bundle gets the manifest's version from build.mjs; the tests get the same one.
export default defineConfig({
  define: { __VERSION__: JSON.stringify(manifest.version) },
  test: {
    include: ["test/**/*.test.ts"],
    environment: "node",
    // A no-break space joins a number to its unit in the card's texts; the tests compare words (see the file).
    setupFiles: ["test/setup-words.ts"],
  },
});
