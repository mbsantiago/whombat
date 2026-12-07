/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "export",
  trailingSlash: true,
  distDir: process.env.WHOMBAT_E2E === "true" ? ".next-e2e" : ".next",
};
module.exports = nextConfig;
