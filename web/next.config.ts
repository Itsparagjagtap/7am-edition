import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  // server code reads the edition JSON from disk (ISR pages + /api/search): ship it with the functions
  outputFileTracingIncludes: {
    "/**": ["./public/editions/**/*"],
  },
  async headers() {
    return [
      {
        source: "/editions/:path*",
        headers: [{ key: "Cache-Control", value: "public, max-age=300, stale-while-revalidate=86400" }],
      },
      {
        source: "/favicons/:path*",
        headers: [{ key: "Cache-Control", value: "public, max-age=604800, immutable" }],
      },
    ];
  },
};

export default nextConfig;
