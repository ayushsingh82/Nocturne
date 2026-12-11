import type { NextConfig } from "next";

// The browser only ever talks to this app. /api/* is forwarded to the Python NOC API by src/app/api/[...path]/route.ts,
// which can inject the API key on the server so it never reaches the browser.
const nextConfig: NextConfig = {
  devIndicators: false,
  output: "standalone",   // self-contained server for the container image (frontend/Dockerfile)
  poweredByHeader: false,
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "same-origin" },
        { key: "X-Frame-Options", value: "DENY" },
      ],
    }];
  },
};

export default nextConfig;
