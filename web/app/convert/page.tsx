"use client";

import dynamic from "next/dynamic";
import { ConvertTool } from "./ConvertTool";

// MapLibre는 WebGL/브라우저 전용 → SSR 비활성(ssr:false는 Client Component에서만 허용).
const MapCanvas = dynamic(
  () => import("@/components/convert/MapCanvas").then((m) => m.MapCanvas),
  { ssr: false },
);

export default function ConvertPage() {
  return (
    <ConvertTool
      renderMap={(onBbox, onReady) => <MapCanvas onBboxChange={onBbox} onReady={onReady} />}
    />
  );
}
