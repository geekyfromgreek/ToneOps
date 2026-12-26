import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  distDir: process.env.NEXT_DIST_DIR || ".next",
  async rewrites() {
    const fallbackOrigin = process.env.VERCEL
      ? "https://toneops.onrender.com"
      : "http://127.0.0.1:8000";
    const apiOrigin = (process.env.TONEOPS_API_ORIGIN || fallbackOrigin).replace(/\/+$/, "");
    return [
      {
        source: "/api/health",
        destination: `${apiOrigin}/health`,
      },
      {
        source: "/api/v1/:path*",
        destination: `${apiOrigin}/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
