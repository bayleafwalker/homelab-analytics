/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  // This repository has its own AGENTS.md, and nothing should ask about upgrades.
  agentRules: false,
  experimental: { agentUpgrade: false },
  // No page uses next/image, so the service that resizes images stays off, and
  // the image library it would need stays out of the container.
  images: { unoptimized: true },
  outputFileTracingExcludes: {
    "*": ["node_modules/sharp/**", "node_modules/@img/**", "node_modules/typescript/**"]
  }
};

export default nextConfig;
