'use client';

// 일정 제목 수정 (신규) — 만든 사람이 모집중일 때만 연다. 허용 여부는 서버가 다시 검사한다.
import { useState, type FormEvent } from 'react';

import Button from '@/_components/ui/Button';
import Modal from '@/_components/ui/Modal';
import { getErrorMessage } from '@/_lib/api/client';
import { useUpdateChinbaEventTitle } from '@/_lib/hooks/useChinba';

interface EditTitleModalProps {
  eventId: string;
  currentTitle: string;
  onClose: () => void;
  onNotify: (message: string, type?: 'success' | 'error' | 'info') => void;
}

export default function EditTitleModal({ eventId, currentTitle, onClose, onNotify }: EditTitleModalProps) {
  const [title, setTitle] = useState(currentTitle);
  const updateTitle = useUpdateChinbaEventTitle(eventId);
  const trimmed = title.trim();
  const canSave = trimmed.length > 0 && trimmed !== currentTitle && !updateTitle.isPending;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!canSave) return;
    try {
      await updateTitle.mutateAsync(trimmed);
      onNotify('제목이 수정되었습니다', 'success');
    } catch (err) {
      onNotify(getErrorMessage(err, '제목을 수정하지 못했습니다'), 'error');
    }
    onClose();
  };

  return (
    <Modal isOpen onClose={onClose} title="제목 수정">
      <form onSubmit={handleSubmit} className="flex flex-col gap-3 px-5 py-4">
        <input
          aria-label="모임 이름"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          maxLength={100}
          autoFocus
          className="w-full rounded-xl border border-gray-200 px-4 py-3 text-sm text-gray-800 outline-none transition-colors focus:border-gray-900"
        />
        <p className="text-xs text-gray-400">후보 날짜는 이미 입력된 시간이 있을 수 있어 바꿀 수 없습니다</p>
        <Button type="submit" variant="primary" size="md" fullWidth disabled={!canSave}>
          {updateTitle.isPending ? '저장 중...' : '저장'}
        </Button>
      </form>
    </Modal>
  );
}
