'use client';

// 수강편람에서 과목을 찾아 시간표에 추가 (신규). 원본의 '에브리타임 시간표 업로드'(AI 분석) 자리를 대신한다.
import { useState, type FormEvent } from 'react';

import { useMutation, useQuery } from '@tanstack/react-query';

import Button from '@/_components/ui/Button';
import { useToast } from '@/_context/ToastContext';
import { getErrorMessage } from '@/_lib/api/client';
import { addClassFromCatalog, searchCatalog, type CatalogCourse } from '@/_lib/api/timetable';

const DAY_LABELS = ['월', '화', '수', '목', '금', '토', '일'];

interface CatalogSearchProps {
  /** 수업을 넣을 학기 (시간표 화면에서 고른 학기) */
  semester: string;
  onAdded: () => void;
}

export default function CatalogSearch({ semester, onAdded }: CatalogSearchProps) {
  const { showToast } = useToast();
  const [input, setInput] = useState('');
  const [keyword, setKeyword] = useState('');

  const { data: courses, isFetching, isError, error } = useQuery({
    queryKey: ['timetable', 'catalog', keyword],
    queryFn: () => searchCatalog(keyword),
    enabled: keyword.length >= 2,
    staleTime: 1000 * 60 * 10,
  });

  const addMutation = useMutation({
    mutationFn: (course: CatalogCourse) => addClassFromCatalog(course, semester),
    onSuccess: (_classes, course) => {
      showToast(`${course.name} 수업을 시간표에 추가했습니다`, 'success');
      onAdded();
    },
    // 이미 추가한 강좌(409) 등 서버가 거절한 이유를 그대로 보여준다
    onError: (err) => showToast(getErrorMessage(err, '추가하지 못했습니다'), 'error'),
  });

  const handleSearch = (e: FormEvent) => {
    e.preventDefault();
    const q = input.trim();
    if (q.length < 2) {
      showToast('검색어를 2자 이상 입력해주세요', 'info');
      return;
    }
    setKeyword(q);
  };

  return (
    <div>
      <p className="text-xs text-gray-500">전북대 이번 학기 개설강좌. 과목명이나 교수명으로 검색합니다</p>

      <form onSubmit={handleSearch} className="mt-3 flex gap-2">
        <input
          className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm outline-none focus:border-gray-900"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="예: 웹서비스설계"
          maxLength={50}
          autoFocus
        />
        <Button type="submit" variant="secondary" size="sm" className="shrink-0" disabled={isFetching}>
          {isFetching ? '검색 중' : '검색'}
        </Button>
      </form>

      {isError && <p className="mt-2 text-xs text-red-500">{getErrorMessage(error, '검색하지 못했습니다')}</p>}
      {courses && courses.length === 0 && (
        <p className="mt-4 text-center text-xs text-gray-400">
          &quot;{keyword}&quot; 검색 결과가 없습니다. 시간표의 빈 칸을 눌러 직접 등록할 수 있습니다
        </p>
      )}

      <ul className="mt-3 flex max-h-80 flex-col gap-2 overflow-y-auto">
        {courses?.map((course) => {
          const adding = addMutation.isPending && addMutation.variables === course;
          return (
            <li
              key={`${course.subject_code}-${course.class_div}`}
              className="flex items-center justify-between gap-2 rounded-lg bg-gray-50 p-2.5"
            >
              <div className="min-w-0">
                <p className="truncate text-sm font-bold">
                  {course.name} <span className="text-xs font-normal text-gray-500">{course.class_div}분반</span>
                </p>
                <p className="truncate text-xs text-gray-500">
                  {[course.professor, course.dept_name, course.credits ? `${course.credits}학점` : null]
                    .filter(Boolean)
                    .join(' · ')}
                </p>
                <p className="text-xs text-gray-700">
                  {course.blocks.map((b) => `${DAY_LABELS[b.day]} ${b.start_time}~${b.end_time}`).join(', ')}
                </p>
              </div>
              <button
                className="shrink-0 rounded-lg bg-gray-900 px-3 py-1.5 text-xs font-bold text-white disabled:bg-gray-400"
                disabled={addMutation.isPending}
                onClick={() => addMutation.mutate(course)}
              >
                {adding ? '추가 중' : '추가'}
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
