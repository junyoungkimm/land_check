import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // 컨테이너 배포용: 추적된 최소 node_modules만 담은 standalone 서버 출력(이미지 축소).
  output: "standalone",
};

export default nextConfig;
