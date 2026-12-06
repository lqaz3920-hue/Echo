import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import InsightsPage from './InsightsPage';
import { jsonResponse, mePayload } from '../test/fixtures';

const observation = {
  id: 'obs-1',
  theme_key: 'reply_uncertainty',
  text: '在最近 2 件你主动保存的经历里，有 2 件提到「回复不明确」。这只是待确认的观察。',
  sample_count: 2,
  status: 'pending',
  generated_by: 'rules',
  label: '规则版 · 非 AI 观察',
  source_cards: [
    { id: 'card-1', title: '第一件事', event_id: 'event-1' },
    { id: 'card-2', title: '第二件事', event_id: 'event-2' },
  ],
  created_at: '2026-11-26T10:00:00+00:00',
  updated_at: '2026-11-26T10:00:00+00:00',
};

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  return render(
    <AntApp>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={['/insights']}
        >
          <Routes>
            <Route path="/insights" element={<InsightsPage />} />
            <Route path="/events/:eventId/card" element={<div>card-page</div>} />
            <Route path="/events" element={<div>events-page</div>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </AntApp>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('InsightsPage', () => {
  it('renders rule observations, source cards and user decisions', async () => {
    const user = userEvent.setup();
    const state = {
      patchBody: null as Record<string, unknown> | null,
      headers: null as Headers | null,
    };
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = (init?.method ?? 'GET').toUpperCase();
        if (url.endsWith('/api/v1/session') && method === 'POST') {
          return jsonResponse(mePayload);
        }
        if (url.endsWith('/api/v1/insights/observations') && method === 'GET') {
          return jsonResponse({
            items: [observation],
            note: '规则版说明',
          });
        }
        if (
          url.endsWith('/api/v1/insights/observations/obs-1') &&
          method === 'PATCH'
        ) {
          state.patchBody = JSON.parse(String(init?.body)) as Record<
            string,
            unknown
          >;
          state.headers = new Headers(init?.headers as HeadersInit);
          return jsonResponse({ ...observation, status: 'accepted' });
        }
        return jsonResponse({ error: { message: 'not found' } }, 404);
      },
    );
    vi.stubGlobal('fetch', fetchMock);
    renderPage();

    expect(await screen.findByText('待确认的重复观察')).toBeInTheDocument();
    expect(screen.getAllByText(/规则版 · 非 AI 观察/).length).toBeGreaterThan(0);
    expect(screen.getByText(/回复不明确/)).toBeInTheDocument();
    expect(screen.getByText('第一件事')).toBeInTheDocument();
    expect(screen.getByText('第二件事')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /愿意记住/ }));

    await waitFor(() => {
      expect(state.patchBody).toEqual({ status: 'accepted' });
    });
    expect(state.headers?.get('X-CSRF-Token')).toBe('csrf-token-123');
  });
});
