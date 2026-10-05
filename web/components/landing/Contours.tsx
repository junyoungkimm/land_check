// 등고선 모티프 배경(재사용). 종이톤 위 옅은 선. 장식용 inline SVG.
export function Contours({ className = "" }: { className?: string }) {
  return (
    <svg
      aria-hidden
      className={"pointer-events-none absolute inset-0 h-full w-full " + className}
      preserveAspectRatio="none"
    >
      <defs>
        <pattern id="contour" width="120" height="120" patternUnits="userSpaceOnUse">
          <path d="M0 60 Q 30 20 60 60 T 120 60" fill="none" stroke="var(--line)" strokeWidth="1" />
          <path d="M0 90 Q 30 50 60 90 T 120 90" fill="none" stroke="var(--line)" strokeWidth="1" />
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill="url(#contour)" opacity="0.6" />
    </svg>
  );
}
