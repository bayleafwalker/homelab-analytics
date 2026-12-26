/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  // No page uses next/image, so the service that resizes images stays off, and
  // the image library it would need stays out of the container.
  images: { unoptimized: true },
  outputFileTracingExcludes: {
    "*": ["node_modules/sharp/**", "node_modules/@img/**", "node_modules/typescript/**"]
  }
};

export default nextConfig;
