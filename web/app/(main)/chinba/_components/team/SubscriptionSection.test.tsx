import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';

import SubscriptionSection from './SubscriptionSection';

const showToast = vi.fn();
vi.mock('@/_context/ToastContext', () => ({ useToast: () => ({ showToast }) }));

describe('SubscriptionSection', () => {
  it('구독하기를 누르면 추후 업데이트 안내만 띄운다', () => {
    render(<SubscriptionSection />);
    fireEvent.click(screen.getByRole('button', { name: '구독하기' }));
    expect(showToast).toHaveBeenCalledWith('추후 업데이트 예정입니다', 'info');
  });
});
