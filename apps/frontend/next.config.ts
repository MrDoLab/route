import type { NextConfig } from "next";
import { resolve } from "node:path";
const config: NextConfig = {
  poweredByHeader: false,
  outputFileTracingRoot: resolve(import.meta.dirname, "../.."),
  serverExternalPackages: ["cheerio", "sharp", "tesseract.js", "tesseract.js-core"],
  outputFileTracingIncludes: { "/api/analyze": [
    "./src/lib/extraction/ocr-worker.cjs", "./.ocr-data/*.gz",
    "../../node_modules/tesseract.js/**/*", "../../node_modules/tesseract.js-core/**/*",
  ], "/api/optimize": ["../../services/optimizer/optimizer.py"] },
  async headers() {
    return [{ source: "/:path*", headers: [
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
      { key: "X-Frame-Options", value: "DENY" },
    ] }];
  },
};
export default config;
