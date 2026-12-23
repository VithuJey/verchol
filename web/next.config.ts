import type { NextConfig } from "next";

const engine = process.env.VERCHOL_API ?? "http://127.0.0.1:8000";

const config: NextConfig = {
  // The engine is reached through this app, so the browser needs no CORS setup.
  rewrites: async () => [{ source: "/api/:path*", destination: `${engine}/:path*` }],
};

export default config;
