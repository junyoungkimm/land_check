import type { Metadata } from "next";
import localFont from "next/font/local";
import { Geist_Mono } from "next/font/google";
import { AuthProvider } from "@/lib/auth";
import "./globals.css";

// Pretendard Variable — 한글+라틴 (system-ui 대체 사실상 표준). 라틴 전용 Geist 대체.
// weight 45 920: 가변 축 전체. WebKit 가변폰트 렌더 버그 방지 위해 범위 명시.
const pretendard = localFont({
  src: "./fonts/PretendardVariable.woff2",
  variable: "--font-pretendard",
  weight: "45 920",
  display: "swap",
  fallback: ["system-ui", "-apple-system", "Apple SD Gothic Neo", "sans-serif"],
});

// 수치·좌표·코드용 모노스페이스
const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000"),
  title: {
    default: "dothe — 한국 지형을 3D·CAD 모델로",
    template: "%s · dothe",
  },
  description:
    "지도에서 영역을 그리면 국가 공인 데이터로 지형·건물·도로·인도를 3D(OBJ·FBX·SketchUp)와 CAD(DXF)로 변환합니다.",
  openGraph: {
    title: "dothe — 한국 지형을 3D·CAD 모델로",
    description:
      "지도에서 영역을 그리면 국가 공인 데이터로 지형·건물·도로를 3D/CAD로 변환합니다.",
    type: "website",
    locale: "ko_KR",
    images: ["/og.png"],
  },
  twitter: {
    card: "summary_large_image",
    title: "dothe — 한국 지형을 3D·CAD 모델로",
    description: "국가 공인 데이터로 지형·건물·도로를 3D/CAD로 변환합니다.",
    images: ["/og.png"],
  },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="ko"
      className={`${pretendard.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
