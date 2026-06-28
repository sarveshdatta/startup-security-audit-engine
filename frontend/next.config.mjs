import path from "node:path";

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Pin the file-tracing root to this app so Next does not infer a workspace
  // root from sibling lockfiles elsewhere in the monorepo.
  outputFileTracingRoot: path.join(import.meta.dirname),
};

export default nextConfig;
