import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  deploymentId: process.env.RENDER_GIT_COMMIT,
};

export default nextConfig;
