import api from './client';
import type {
  TimetableData,
  TimetableClass,
  ClassDetail,
} from '@/_types/timetable';

interface DeleteTimetableClassResponse {
  message: string;
  class_id: number;
  deleted_class_ids?: number[];
}

// 현재 유저 시간표 조회
export const getUserTimetable = async (semester?: string) => {
  try {
    const response = await api.get<TimetableData>('/timetable', {
      params: semester ? { semester } : {},
    });
    return response.data;
  } catch (error: any) {
    if (error.response?.status === 404) {
      return null;
    }
    throw error;
  }
};

// 수업/일정 개별 추가
export const addTimetableClass = async (data: {
  name: string;
  professor?: string;
  location?: string;
  day: number;
  start_time: string;
  end_time: string;
}, semester?: string) => {
  const response = await api.post<TimetableClass>('/timetable/classes', data, {
    params: semester ? { semester } : {},
  });
  return response.data;
};

// 수업/일정 개별 수정
export const updateTimetableClass = async (classId: number, data: {
  name?: string;
  professor?: string;
  location?: string;
  day?: number;
  start_time?: string;
  end_time?: string;
}) => {
  const response = await api.patch<TimetableClass>(`/timetable/classes/${classId}`, data);
  return response.data;
};

// 수업/일정 개별 삭제
export const deleteTimetableClass = async (classId: number) => {
  const response = await api.delete<DeleteTimetableClassResponse>(`/timetable/classes/${classId}`);
  return response.data;
};

// 시간표 전체 삭제
export const deleteTimetable = async (semester?: string) => {
  const response = await api.delete('/timetable', {
    params: semester ? { semester } : {},
  });
  return response.data;
};

// 수업 상세 정보 조회 (수강편람 연동)
export const getClassDetail = async (classId: number, semester?: string) => {
  const response = await api.get<ClassDetail>(`/timetable/classes/${classId}/detail`, {
    params: semester ? { semester } : {},
  });
  return response.data;
};

// ===== zero-timeline 에서 추가: 수강편람 =====

/** 수강편람 강좌 (과목코드 + 분반). 요일별 시간은 blocks 에 들어 있다. */
export interface CatalogCourse {
  subject_code: string;
  class_div: string;
  name: string;
  professor: string | null;
  dept_name: string | null;
  credits: number | null;
  course_type: string | null;
  blocks: { day: number; start_time: string; end_time: string; location: string | null }[];
}

export async function searchCatalog(q: string): Promise<CatalogCourse[]> {
  const res = await api.get('/timetable/catalog/courses', { params: { q } });
  return res.data;
}

/** 수강편람 강좌를 시간표에 추가 — 요일별 수업이 한 번에 저장된다. 이미 추가한 강좌면 409. */
export async function addClassFromCatalog(
  course: Pick<CatalogCourse, 'subject_code' | 'class_div'>,
  semester?: string,
): Promise<unknown> {
  const res = await api.post(
    '/timetable/classes/from-catalog',
    { subject_code: course.subject_code, class_div: course.class_div },
    { params: semester ? { semester } : undefined },
  );
  return res.data;
}
