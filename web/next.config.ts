import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  // The first version of the site answered on /ask?q=...: those links open the chat instead.
  async redirects() {
    return [{ source: "/ask", destination: "/", permanent: false }];
  },
};

export default nextConfig;
