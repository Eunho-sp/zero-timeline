import nextVitals from 'eslint-config-next/core-web-vitals';
import nextTs from 'eslint-config-next/typescript';

const config = [
  ...nextVitals,
  ...nextTs,
  { ignores: ['.next/**', 'out/**', 'node_modules/**', 'next-env.d.ts'] },
  {
    rules: {
      // 원본에서 가져온 화면이 쓰는 패턴(catch (err: any), 마운트 시 localStorage 복원)을 그대로 둔다
      '@typescript-eslint/no-explicit-any': 'off',
      'react-hooks/set-state-in-effect': 'off',
      // React Compiler 를 쓰지 않으므로 수동 useCallback 을 컴파일러 기준으로 검사하지 않는다
      'react-hooks/preserve-manual-memoization': 'off',
      // 원본 화면의 문구(따옴표)를 그대로 둔다
      'react/no-unescaped-entities': 'off',
    },
  },
];

export default config;
