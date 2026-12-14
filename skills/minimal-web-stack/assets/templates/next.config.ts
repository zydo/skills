import type { NextConfig } from "next";

// R6: multi-instance correctness without ISR or `use cache`.
const nextConfig: NextConfig = {
  // Long-lived standalone Node process (§2).
  output: "standalone",

  // Version-skew detection across rolling deploys. Render injects this env var.
  deploymentId: process.env.RENDER_GIT_COMMIT,

  async headers() {
    return [
      {
        // vercel/next.js#99165: Server Action responses can bypass the
        // deploymentId skew check. The issue's workaround: send the deployment
        // id on every response so the client can detect skew itself. Pair with
        // the client-side refresh fallback (a failed Server Action prompts a
        // full reload).
        source: "/:path*",
        headers: [
          {
            key: "x-nextjs-deployment-id",
            value: process.env.RENDER_GIT_COMMIT ?? "",
          },
        ],
      },
    ];
  },

  // Deliberately absent (R6): `revalidate`/ISR and `use cache` need a shared
  // cacheHandler under multiple instances. Do not add them without reading
  // references/nextjs.md.
  //
  // Deliberately absent: image optimization beyond repo-static assets.
  // User-image variants are produced by the worker at upload time (§9.3).
};

export default nextConfig;
