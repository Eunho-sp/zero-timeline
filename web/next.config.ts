import type { NextConfig } from 'next';

const isDev = process.env.NODE_ENV === 'development';

// 배포: 정적 파일로 내보내 nginx 가 서비스한다. API 는 같은 주소의 /api/ 로 프록시된다.
// 개발: next dev 가 /api/* 요청을 로컬 API 서버(8000)로 넘긴다.
// 화면 코드는 두 경우 모두 상대 경로 '/api' 만 쓴다 — 주소를 코드에 적지 않는다.
const nextConfig: NextConfig = {
  ...(isDev
    ? {
        async rewrites() {
          const target = process.env.DEV_API_PROXY ?? 'http://127.0.0.1:8000';
          return [{ source: '/api/:path*', destination: `${target}/:path*` }];
        },
      }
    : { output: 'export' as const }),
  trailingSlash: true,
  images: { unoptimized: true },
  outputFileTracingRoot: __dirname,
};

export default nextConfig;
