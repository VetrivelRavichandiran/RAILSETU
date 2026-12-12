/** @type {import('next').NextConfig} */
// The browser calls /api/*, and Next proxies it to the backend. BACKEND_URL lets
// a deployment point at another host without changing code; the default keeps
// local development as it was.
const backendUrl = process.env.BACKEND_URL || "http://localhost:8000";

const nextConfig = {
  reactStrictMode: true,
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${backendUrl}/api/:path*`,
      },
    ];
  },
};

module.exports = nextConfig;
