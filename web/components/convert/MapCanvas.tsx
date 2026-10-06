"use client";

import { useEffect, useRef } from "react";
import * as maplibregl from "maplibre-gl";
import { TerraDraw, TerraDrawRectangleMode } from "terra-draw";
import { TerraDrawMapLibreGLAdapter } from "terra-draw-maplibre-gl-adapter";
import "maplibre-gl/dist/maplibre-gl.css";
import type { Bbox } from "@/lib/bbox";
import { ringToBbox, suggestBboxAround } from "@/lib/bbox";
import { rectFeature } from "@/lib/rectFeature";
import type { GeoJSONStoreFeatures } from "terra-draw";
import { buildMapStyle } from "./mapStyle";

export type MapController = {
  dropPin: (lat: number, lon: number) => void;
  // 제안 사각형을 만들고 지도를 그 영역에 맞춰 프레이밍(카메라 이동 포함)한다.
  suggestArea: (lat: number, lon: number) => void;
  clearSelection: () => void;
};

type Props = {
  onBboxChange: (bbox: Bbox | null) => void;
  onReady?: (controller: MapController) => void;
  center?: [number, number];
  zoom?: number;
};

export function MapCanvas({ onBboxChange, onReady, center = [126.917, 35.163], zoom = 14 }: Props) {
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!ref.current) return;

    // e2e/수동 테스트용 좌표 주입 훅(지도 드래그 상호작용 대체 — 스펙 §7 "좌표 프로그램 주입 허용").
    // 지도 초기화보다 먼저 등록해 headless WebGL 상태와 무관하게 bbox 주입이 동작하도록 한다.
    const win = window as unknown as { __setBbox?: (b: Bbox) => void };
    win.__setBbox = (b: Bbox) => onBboxChange(b);

    const map = new maplibregl.Map({
      container: ref.current,
      style: buildMapStyle(
        process.env.NEXT_PUBLIC_MAP_TILE_URL || undefined,
        process.env.NEXT_PUBLIC_MAP_ATTRIBUTION || undefined,
      ),
      center,
      zoom,
    });

    map.addControl(new maplibregl.NavigationControl(), "top-right");
    map.addControl(
      new maplibregl.GeolocateControl({ positionOptions: { enableHighAccuracy: true }, trackUserLocation: false }),
      "top-right",
    );

    let marker: maplibregl.Marker | null = null;

    // adapter v1.4.1: 설정은 { map } 만 — 구버전의 lib 인자는 제거됨.
    const draw = new TerraDraw({
      adapter: new TerraDrawMapLibreGLAdapter({ map }),
      modes: [new TerraDrawRectangleMode()],
    });

    map.on("load", () => {
      draw.start();
      draw.setMode("rectangle");

      const controller: MapController = {
        dropPin: (lat, lon) => {
          marker?.remove();
          marker = new maplibregl.Marker().setLngLat([lon, lat]).addTo(map);
        },
        suggestArea: (lat, lon) => {
          const bbox = suggestBboxAround(lat, lon);
          draw.clear(); // 단일 영역 유지(중복 id "already exists" 방지)
          const feature = rectFeature(bbox, crypto.randomUUID()) as unknown as GeoJSONStoreFeatures;
          const validation = draw.addFeatures([feature]);
          if (!validation.every((v) => v.valid)) {
            // 거부되면 지도에 사각형이 없으므로 bbox도 올리지 않는다(팬텀 면적 방지).
            console.error("[map] suggestArea rejected:", validation);
            return;
          }
          const [w, s, e, n] = bbox;
          // 고정 zoom 대신 제안 사각형에 맞춰 프레이밍 — 장거리 이동도 항상 영역이 꽉 차게 보인다.
          map.fitBounds(
            [
              [w, s],
              [e, n],
            ],
            { padding: 64, maxZoom: 16, duration: 700 },
          );
          onBboxChange(bbox);
        },
        clearSelection: () => {
          draw.clear();
          marker?.remove();
          marker = null;
          onBboxChange(null);
        },
      };
      onReady?.(controller);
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
      delete win.__setBbox;
      marker?.remove();
      draw.stop();
      map.remove();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return <div ref={ref} className="h-full w-full" data-testid="map-canvas" />;
}
