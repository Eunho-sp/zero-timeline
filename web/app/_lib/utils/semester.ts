// [zero-timeline] 학기 계산. 서버 api/app/services/semester.py 와 같은 기준을 쓴다.
// 3~8월 → 그 해 1학기, 9~12월 → 그 해 2학기, 1~2월 → 전년도 2학기.
// 방학을 별도 학기로 보면 1월 1일에 등록해 둔 2학기 시간표가 갑자기 안 보인다.

const SEMESTER_LABELS: Record<string, string> = {
  '1': '1학기',
  summer: '여름학기',
  '2': '2학기',
  winter: '겨울학기',
};

export function getCurrentSemester(now: Date = new Date()): string {
  const year = now.getFullYear();
  const month = now.getMonth() + 1;
  if (month <= 2) return `${year - 1}-2`;
  if (month <= 8) return `${year}-1`;
  return `${year}-2`;
}

export function getSemesterOptions(now: Date = new Date()): { value: string; label: string }[] {
  const year = now.getFullYear();
  const month = now.getMonth() + 1;
  // 1~2월에는 전년도 학기가 기준이고, 다가오는 1학기도 미리 고를 수 있게 한다
  const baseYear = month <= 2 ? year - 1 : year;
  const options = ['1', 'summer', '2', 'winter'].map((key) => ({
    value: `${baseYear}-${key}`,
    label: `${baseYear} ${SEMESTER_LABELS[key]}`,
  }));
  if (month <= 2) {
    options.push({ value: `${year}-1`, label: `${year} ${SEMESTER_LABELS['1']}` });
  }
  return options;
}
