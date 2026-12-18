import { describe, expect, it } from 'vitest';

import { getCurrentSemester, getSemesterOptions } from './semester';

describe('getCurrentSemester', () => {
  it('서버와 같은 기준으로 학기를 정한다', () => {
    expect(getCurrentSemester(new Date(2026, 11, 15))).toBe('2026-2');
    expect(getCurrentSemester(new Date(2027, 0, 10))).toBe('2026-2');
    expect(getCurrentSemester(new Date(2027, 1, 28))).toBe('2026-2');
    expect(getCurrentSemester(new Date(2027, 2, 2))).toBe('2027-1');
    expect(getCurrentSemester(new Date(2027, 7, 31))).toBe('2027-1');
    expect(getCurrentSemester(new Date(2027, 8, 1))).toBe('2027-2');
  });
});

describe('getSemesterOptions', () => {
  it('1~2월에는 전년도 학기와 다가오는 1학기를 보여준다', () => {
    const values = getSemesterOptions(new Date(2027, 0, 10)).map((o) => o.value);
    expect(values).toEqual(['2026-1', '2026-summer', '2026-2', '2026-winter', '2027-1']);
  });

  it('선택지에는 항상 현재 학기가 들어 있다', () => {
    for (let month = 0; month < 12; month++) {
      const now = new Date(2027, month, 15);
      const values = getSemesterOptions(now).map((o) => o.value);
      expect(values).toContain(getCurrentSemester(now));
    }
  });
});
