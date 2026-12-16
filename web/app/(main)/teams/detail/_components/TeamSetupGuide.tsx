'use client';

import { useState } from 'react';

import { FiCopy, FiShare2, FiUsers } from 'react-icons/fi';

import { formatInviteUrl } from '@/_lib/utils/teamDisplay';

interface TeamSetupGuideProps {
  inviteCode: string | null;
  terminology?: 'team' | 'club';
}

export default function TeamSetupGuide({
  inviteCode,
  terminology = 'team',
}: TeamSetupGuideProps) {
  const [copied, setCopied] = useState(false);

  const inviteUrl = inviteCode ? formatInviteUrl(inviteCode) : null;

  const handleCopy = async () => {
    if (!inviteUrl) return;
    try {
      await navigator.clipboard.writeText(inviteUrl);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // silent fail
    }
  };

  const handleShare = async () => {
    if (!inviteUrl) return;
    if (navigator.share) {
      try {
        await navigator.share({
          title: terminology === 'club' ? '동아리 초대' : '팀 초대',
          text: terminology === 'club' ? '동아리에 참여하세요!' : '팀에 참여하세요!',
          url: inviteUrl,
        });
      } catch {
        // User cancelled
      }
    } else {
      handleCopy();
    }
  };

  return (
    <div className="rounded-xl bg-gradient-to-r from-emerald-100 to-teal-50 p-4 space-y-3">
      <div className="flex items-start gap-3">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-200">
          <FiUsers size={14} className="text-emerald-700" />
        </div>
        <div className="flex-1">
          <p className="text-sm font-medium text-gray-700">
            {terminology === 'club' ? '회원을 초대하세요' : '팀원을 초대하세요'}
          </p>
          <p className="text-xs text-gray-500 mt-0.5">
            초대 링크를 공유해서 {terminology === 'club' ? '회원을' : '팀원을'} 모아보세요
          </p>
          {inviteUrl && (
            <div className="flex gap-2 mt-2.5">
              <button
                onClick={handleCopy}
                className="flex items-center gap-1.5 rounded-lg border border-gray-200 bg-white px-3 py-1.5 text-xs font-medium text-gray-700 transition-colors hover:bg-gray-50 active:scale-95"
              >
                <FiCopy size={12} />
                {copied ? '복사됨' : '링크 복사'}
              </button>
              <button
                onClick={handleShare}
                className="flex items-center gap-1.5 rounded-lg bg-gray-900 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-gray-800 active:scale-95"
              >
                <FiShare2 size={12} />
                공유하기
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
