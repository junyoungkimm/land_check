// 결과 쇼케이스. 구현 중 실제 계림동 렌더(poc/out_gyerim_v4) 이미지로 교체 가능.
export function OutputShowcase() {
  return (
    <section className="border-t border-line bg-white px-6 py-20">
      <div className="mx-auto max-w-4xl text-center">
        <h2 className="text-2xl font-bold text-ink">실제 데이터로 만든 모델</h2>
        <p className="mt-2 text-ink/70">
          지형·건물·지적·도로·인도·차선까지 — 한국 국가 공인 데이터 기반.
        </p>
        <div className="mt-8 flex aspect-video items-center justify-center rounded-lg border border-line bg-paper text-ink/40">
          렌더 미리보기 (계림동)
        </div>
      </div>
    </section>
  );
}
