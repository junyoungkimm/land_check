import Image from "next/image";

// 실제 계림동 산출물 렌더. poc/render_showcase.py 가 VWorld(건물·지적·피복·인도)
// + terrarium 개방 DEM 으로 직접 생성 → 저작권 소스 확정(폐기한 NGII 전무).
const SHOTS = [
  {
    src: "/showcase/model-3d.png",
    alt: "계림동 3D 모델 — 실제 지형 기복 위에 건물·도로가 올라간 오블리크 뷰",
    label: "3D 모델",
    formats: "OBJ · FBX · SketchUp · 3DS",
    blurb: "실제 지형 기복 위에 건물·도로·녹지를 올린 3D 매싱 모델.",
  },
  {
    src: "/showcase/site-plan.png",
    alt: "계림동 채색 평면도 — 도로·건물·지적·녹지를 클래스별로 구분한 2D 플랜",
    label: "2D 평면도",
    formats: "DXF (CAD)",
    blurb: "클래스별로 구분된 정밀 벡터 평면 — 도로·건물·지적·녹지.",
  },
];

export function OutputShowcase() {
  return (
    <section className="border-t border-line bg-white px-6 py-20">
      <div className="mx-auto max-w-5xl">
        <div className="text-center">
          <h2 className="text-2xl font-bold text-ink">실제 데이터로 만든 모델</h2>
          <p className="mt-2 text-ink/70">
            지형·건물·지적·도로·인도·차선까지 — 한국 국가 공인 데이터 기반.
          </p>
        </div>
        <div className="mt-10 grid gap-6 md:grid-cols-2">
          {SHOTS.map((shot) => (
            <figure
              key={shot.src}
              className="overflow-hidden rounded-xl border border-line bg-paper"
            >
              <div className="relative h-[280px]">
                <Image
                  src={shot.src}
                  alt={shot.alt}
                  fill
                  sizes="(min-width: 768px) 48vw, 92vw"
                  className="object-contain p-4"
                />
              </div>
              <figcaption className="border-t border-line bg-white px-5 py-4 text-left">
                <div className="flex items-baseline justify-between gap-2">
                  <span className="text-sm font-semibold text-ink">{shot.label}</span>
                  <span className="text-xs text-ink/50">{shot.formats}</span>
                </div>
                <p className="mt-1 text-xs text-ink/60">{shot.blurb}</p>
              </figcaption>
            </figure>
          ))}
        </div>
        <p className="mt-6 text-center text-xs text-ink/50">
          광주 계림동 · VWorld 공개데이터 + 개방 고도데이터로 생성
        </p>
      </div>
    </section>
  );
}
