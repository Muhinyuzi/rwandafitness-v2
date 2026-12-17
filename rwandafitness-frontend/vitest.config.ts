import {defineConfig} from "vitest/config";

import {fileURLToPath, URL} from "node:url";


// =========================================================
// VITEST CONFIGURATION
// =========================================================

export default defineConfig({

  resolve: {

    alias: {

      "@": fileURLToPath(
        new URL("./", import.meta.url),
      ),

    },

  },

  test: {

    environment: "node",

    globals: false,

    include: [
      "features/**/*.test.ts",
      "lib/**/*.test.ts",
    ],

    exclude: [
      "node_modules/**",
      ".next/**",
    ],

    clearMocks: true,

    restoreMocks: true,

  },

});