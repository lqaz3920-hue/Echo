import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import FollowUpCard from './FollowUpCard';
import { jsonResponse, mePayload } from '../test/fixtures';

function renderCard() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  return render(
    <AntApp>
      <QueryClientProvider client={queryClient}>
        <FollowUpCard eventId="event-1" />
      </QueryClientProvider>
    </AntApp>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('FollowUpCard', () => {
  it('is optional and stays collapsed by default', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/follow-up')) return jsonResponse(null);
        return jsonResponse({ detail: 'not found' }, 404);
      }),
    );

    renderCard();
    expect(await screen.findByText('后来怎么样了？')).toBeInTheDocument();
    // 默认不展开表单，不打扰用户
    const form = screen.getByText('留一条反馈（可选）');
    expect(form).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '保存反馈' })).toBeNull();
  });

  it('saves a feedback and shows it afterwards', async () => {
    let saved = false;
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.endsWith('/api/v1/session')) return jsonResponse(mePayload);
        if (url.includes('/follow-up')) {
          if (init?.method === 'PUT') {
            saved = true;
            return jsonResponse({
              id: 'f-1',
              event_id: 'event-1',
              communicated: 'yes',
              communicated_label: '已经聊过了',
              got_new_info: 'yes',
              got_new_info_label: '知道了新信息',
              helpfulness: 'helpful',
              helpfulness_label: '对这次有帮助',
              feeling_note: '',
              created_at: '2026-12-06T10:00:00+00:00',
              updated_at: '2026-12-06T10:00:00+00:00',
            });
          }
          return jsonResponse(
            saved
              ? {
                  id: 'f-1',
                  event_id: 'event-1',
                  communicated: 'yes',
                  communicated_label: '已经聊过了',
                  got_new_info: 'yes',
                  got_new_info_label: '知道了新信息',
                  helpfulness: 'helpful',
                  helpfulness_label: '对这次有帮助',
                  feeling_note: '',
                  created_at: '2026-12-06T10:00:00+00:00',
                  updated_at: '2026-12-06T10:00:00+00:00',
                }
              : null,
          );
        }
        return jsonResponse({ detail: 'not found' }, 404);
      }),
    );

    renderCard();
    await userEvent.click(await screen.findByText('留一条反馈（可选）'));
    await userEvent.click(await screen.findByRole('button', { name: '已经聊过了' }));
    await userEvent.click(screen.getByRole('button', { name: '知道了新信息' }));
    await userEvent.click(screen.getByRole('button', { name: '对这次有帮助' }));
    await userEvent.click(screen.getByRole('button', { name: '保存反馈' }));

    await waitFor(() => {
      expect(screen.getByText('知道了新信息')).toBeInTheDocument();
    });
    expect(screen.getByText('对这次有帮助')).toBeInTheDocument();
  });

  it('never turns "not helpful" into a failure verdict', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/follow-up')) {
          return jsonResponse({
            id: 'f-2',
            event_id: 'event-1',
            communicated: 'no',
            communicated_label: '还没有聊',
            got_new_info: 'no',
            got_new_info_label: '没有新信息',
            helpfulness: 'not_helpful',
            helpfulness_label: '这次没帮上',
            feeling_note: '',
            created_at: '2026-12-06T10:00:00+00:00',
            updated_at: '2026-12-06T10:00:00+00:00',
          });
        }
        return jsonResponse({ detail: 'not found' }, 404);
      }),
    );

    const { container } = renderCard();
    await waitFor(() => {
      expect(screen.getByText('这次没帮上')).toBeInTheDocument();
    });
    const text = container.textContent ?? '';
    for (const banned of ['改善', '修复', '失败']) {
      expect(text).not.toContain(banned);
    }
  });
});