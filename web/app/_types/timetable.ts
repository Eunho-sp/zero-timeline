export interface TimetableClass {
  id: number;
  name: string;
  professor?: string | null;
  location?: string | null;
  day: number;            // 0=월 ~ 6=일
  start_time: string;     // "09:00"
  end_time: string;       // "10:30"
}

export interface TimetableData {
  id: number;
  user_id: number;
  semester: string;
  classes: TimetableClass[];
  created_at: string;
  updated_at: string;
}

export interface ClassDetail {
  class_id: number;
  name: string;
  professor: string | null;
  location: string | null;
  day: number;
  start_time: string;
  end_time: string;
  credits: number | null;
  course_type: string | null;
  class_div: string | null;
  grade_type: string | null;
  dept_name: string | null;
  subject_code: string | null;
  lecture_type: string | null;
  language: string | null;
  capacity: number | null;
  enrolled: number | null;
  hours: number | null;
  target: string | null;
  field_area: string | null;
  field_detail: string | null;
}
