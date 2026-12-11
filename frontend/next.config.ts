import type { NextConfig } from "next";

const isDevelopment = process.env.NODE_ENV === "development";

/**
 * React's development build uses eval() to reconstruct cross-environment
 * callstacks, so `unsafe-eval` is only allowed while running `next dev`.
 * Production builds never need it.
 */
const contentSecurityPolicy = [
  "default-src 'self'",
  isDevelopment
    ? "script-src 'self' 'unsafe-inline' 'unsafe-eval'"
    : "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  isDevelopment ? "connect-src 'self' ws: wss:" : "connect-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  {
    key: "Permissions-Policy",
    value: "camera=(), microphone=(), geolocation=()",
  },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
  { key: "X-DNS-Prefetch-Control", value: "off" },
  ...(process.env.NODE_ENV === "production"
    ? [
        {
          key: "Strict-Transport-Security",
          value: "max-age=63072000; includeSubDomains; preload",
        },
      ]
    : []),
  {
    key: "Content-Security-Policy",
    value: contentSecurityPolicy,
  },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  reactCompiler: true,
  // The standalone output is what the production Docker image runs
  // (`frontend/Dockerfile`): a self-contained server with only the files
  // it actually loads. It is switched on **only** for the production
  // build, so that `next dev` is unaffected — the development server
  // does not produce a standalone bundle and asks for one to be missing.
  ...(process.env.NEXT_OUTPUT === "standalone"
    ? { output: "standalone" as const }
    : {}),
  // In development `next dev` serves the app on its own, so nothing routes
  // `/api/*` to the API and every call would hit the frontend's own 404. This
  // rewrite is that route for local development: the browser still sees one
  // origin, so the session cookie stays first-party and no CORS is involved.
  // In production the reverse proxy owns `/api/*` (`infra/Caddyfile`) before a
  // request ever reaches the frontend, so this is not part of the deployed
  // path. `127.0.0.1` rather than `localhost`, because the API binds IPv4.
  ...(isDevelopment
    ? {
        async rewrites() {
          return [
            {
              source: "/api/:path*",
              destination: "http://127.0.0.1:8000/api/:path*",
            },
          ];
        },
      }
    : {}),
  async headers() {
    return [
      {
        source: "/:path*",
        headers: securityHeaders,
      },
    ];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;