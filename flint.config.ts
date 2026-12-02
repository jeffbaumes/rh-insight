import { defineConfig } from "@anbcodes/flint/config";

// Static site only: `npm run deploy` builds dist/ and uploads it to https://rh.io27.com.
export default defineConfig({
  worker: {
    name: "rh-insight",
    assets: {
      directory: "./dist",
    },
    domains: ["rh.io27.com"],
  },
  build: {
    command: "sh build.sh",
  },
});
