import type { NextConfig } from "next";

// Tamamen istemci tarafında çalışan bir arayüz: statik dosyalar olarak dışa aktarılır,
// böylece Render/Vercel gibi herhangi bir statik barındırmada uyumadan ve ücretsiz çalışır.
const nextConfig: NextConfig = {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
};

export default nextConfig;
