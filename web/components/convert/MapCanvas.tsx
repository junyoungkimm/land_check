"use client";

import { useEffect, useRef } from "react";
import * as maplibregl from "maplibre-gl";
import { TerraDraw, TerraDrawRectangleMode } from "terra-draw";
import { TerraDrawMapLibreGLAdapter } from "terra-draw-maplibre-gl-adapter";
import "maplibre-gl/dist/maplibre-gl.css";
import type { Bbox } from "@/lib/bbox";
import { ringToBbox } from "@/lib/bbox";
import { buildMapStyle } from "./mapStyle";

type Props = {
  onBboxChange: (bbox: Bbox | null) => void;
  center?: [number, number];
  zoom?: number;
};

export function MapCanvas({ onBboxChange, center = [126.917, 35.163], zoom = 14 }: Props) {
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!ref.current) return;
    const map = new maplibregl.Map({
      container: ref.current,
      style: buildMapStyle(
        process.env.NEXT_PUBLIC_MAP_TILE_URL || undefined,
        process.env.NEXT_PUBLIC_MAP_ATTRIBUTION || undefined,
      ),
      center,
      zoom,
    });

    // adapter v1.4.1: 설정은 { map } 만 — 구버전의 lib 인자는 제거됨.
    const draw = new TerraDraw({
      adapter: new TerraDrawMapLibreGLAdapter({ map }),
      modes: [new TerraDrawRectangleMode()],
    });

    map.on("load", () => {
      draw.start();
      draw.setMode("rectangle");
    });

    // 사각형 완성 시 bbox 추출. 새로 그리면 기존 사각형 제거(단일 영역 유지).
    // finish 리스너는 (id: FeatureId, context) — id는 추론에 맡긴다(string|number).
    draw.on("finish", (id) => {
      const snapshot = draw.getSnapshot();
      const stale = snapshot.filter((f) => f.id !== undefined && f.id !== id).map((f) => f.id!);
      if (stale.length) draw.removeFeatures(stale);
      const feature = snapshot.find((f) => f.id === id);
      const ring =
        feature?.geometry.type === "Polygon" ? feature.geometry.coordinates[0] : null;
      onBboxChange(ring ? ringToBbox(ring) : null);
    });

    return () => {
      draw.stop();
      map.remove();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return <div ref={ref} className="h-full w-full" data-testid="map-canvas" />;
}
