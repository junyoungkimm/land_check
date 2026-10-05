const STEPS = [
  { n: "01", title: "영역 선택", desc: "지도에서 변환할 영역을 사각형으로 그립니다." },
  { n: "02", title: "포맷·옵션", desc: "OBJ·FBX·SketchUp·DXF 등 필요한 포맷과 옵션을 고릅니다." },
  { n: "03", title: "변환·다운로드", desc: "서버가 모델을 생성하면 zip으로 내려받습니다." },
];

export function HowItWorks() {
  return (
    <section className="border-t border-line px-6 py-20">
      <div className="mx-auto grid max-w-4xl gap-8 sm:grid-cols-3">
        {STEPS.map((s) => (
          <div key={s.n}>
            <div className="text-2xl font-bold text-accent">{s.n}</div>
            <h3 className="mt-2 font-semibold text-ink">{s.title}</h3>
            <p className="mt-1 text-sm text-ink/70">{s.desc}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
