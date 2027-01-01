import type { NextConfig } from "next";
import { PHASE_DEVELOPMENT_SERVER } from "next/constants";

const backendUrl = process.env.BACKEND_INTERNAL_URL ?? "http://127.0.0.1:8000";

const nextConfig = (phase: string): NextConfig => ({
  // Keep next dev's cache separate from next build/start. Running a build
  // alongside the local dev server otherwise replaces chunks the dev server
  // still has in its manifest, producing "Cannot find module './<id>.js'".
  distDir: phase === PHASE_DEVELOPMENT_SERVER ? ".next" : ".next-build",
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `${backendUrl}/api/v1/:path*`,
      },
    ];
  },
});

export default nextConfig;
