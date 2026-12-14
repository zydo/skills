import type { NextConfig } from "next";

// VIOLATION: the deploymentId option is absent (R6).
const nextConfig: NextConfig = {
  output: "standalone",
};

export default nextConfig;
