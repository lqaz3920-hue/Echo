import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RequireSession from '../components/RequireSession';
import InviteLandingPage from './InviteLandingPage';
import { jsonResponse, mePayload } from '../test/fixtures';

function renderLanding() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  return render(
    <AntApp>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={['/invite?token=invite-token-1234567890']}
        >
          <Routes>
            <Route
              path="/invite"
              element={
                <RequireSession>
                  <InviteLandingPage />
                </RequireSession>
              }
            />
            <Route
              path="/events/:eventId/together"
              element={<div>together-page</div>}
            />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </AntApp>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('InviteLandingPage', () => {
  it('previews the invite and accepts it with CSRF', async () => {
    const user = userEvent.setup();
    const state = {
      previewBody: null as Record<string, unknown> | null,
      acceptBody: null as Record<string, unknown> | null,
      acceptHeaders: null as Headers | null,
    };
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = (init?.method ?? 'GET').toUpperCase();
        if (url.endsWith('/api/v1/session') && method === 'POST') {
          return jsonResponse(mePayload);
        }
        if (url.endsWith('/api/v1/invites/preview')) {
          state.previewBody = JSON.parse(String(init?.body)) as Record<
            string,
            unknown
          >;
          return jsonResponse({
            status: 'active',
            valid: true,
            event_id: 'event-1',
            event_title: '约好周末见面，对方临时取消',
            purpose: '想理解自己的失落，也想练习怎么表达。',
            estimated_minutes: 15,
            expires_at: '2026-12-03T10:00:00+00:00',
            message: '这是一个自愿参加的双人回看邀请。',
          });
        }
        if (url.endsWith('/api/v1/invites/accept')) {
          state.acceptBody = JSON.parse(String(init?.body)) as Record<
            string,
            unknown
          >;
          state.acceptHeaders = new Headers(init?.headers as HeadersInit);
          return jsonResponse({
            event_id: 'event-1',
            status: 'accepted',
            together_path: '/events/event-1/together',
          });
        }
        return jsonResponse({ error: { message: 'not found' } }, 404);
      },
    );
    vi.stubGlobal('fetch', fetchMock);
    renderLanding();

    expect(await screen.findByText('你要加入吗？')).toBeInTheDocument();
    expect(screen.getByText('邀请目的')).toBeInTheDocument();
    expect(state.previewBody).toEqual({ token: 'invite-token-1234567890' });

    await user.click(screen.getByRole('button', { name: /愿意加入/ }));

    expect(await screen.findByText('together-page')).toBeInTheDocument();
    expect(state.acceptBody).toEqual({ token: 'invite-token-1234567890' });
    expect(state.acceptHeaders?.get('X-CSRF-Token')).toBe('csrf-token-123');
  });
});
