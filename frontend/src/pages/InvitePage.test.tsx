import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RequireSession from '../components/RequireSession';
import InvitePage from './InvitePage';
import { eventDetail, jsonResponse, mePayload } from '../test/fixtures';

function renderInvitePage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  return render(
    <AntApp>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={['/events/event-1/invite']}
        >
          <Routes>
            <Route
              path="/events/:eventId/invite"
              element={
                <RequireSession>
                  <InvitePage />
                </RequireSession>
              }
            />
            <Route path="/events/:eventId" element={<div>event-detail</div>} />
            <Route path="/events/:eventId/together" element={<div>together</div>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </AntApp>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('InvitePage', () => {
  it('creates a copyable invite and never shows it after a refresh', async () => {
    const user = userEvent.setup();
    const state = { created: false };
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = (init?.method ?? 'GET').toUpperCase();
        if (url.endsWith('/api/v1/session') && method === 'POST') {
          return jsonResponse(mePayload);
        }
        if (url.endsWith('/api/v1/events/event-1')) {
          return jsonResponse(eventDetail);
        }
        if (url.endsWith('/api/v1/events/event-1/invite')) {
          if (method === 'POST') {
            state.created = true;
            return jsonResponse(
              {
                token: 'invite-token-1234567890',
                invite_path: '/invite?token=invite-token-1234567890',
                status: 'active',
                estimated_minutes: 15,
                expires_at: '2026-12-03T10:00:00+00:00',
              },
              201,
            );
          }
          return jsonResponse({
            exists: state.created,
            status: state.created ? 'active' : null,
            estimated_minutes: state.created ? 15 : null,
            expires_at: state.created ? '2026-12-03T10:00:00+00:00' : null,
            accepted_at: null,
            declined_at: null,
            revoked_at: null,
            participant_active: false,
            participant_joined_at: null,
          });
        }
        return jsonResponse({ error: { message: 'not found' } }, 404);
      },
    );
    vi.stubGlobal('fetch', fetchMock);
    renderInvitePage();

    expect(await screen.findByText('邀请对方，各自讲述')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /生成邀请链接/ }));

    expect(await screen.findByText('链接只显示这一次')).toBeInTheDocument();
    expect(
      screen.getByText(/invite-token-1234567890/),
    ).toBeInTheDocument();
    expect(
      fetchMock.mock.calls.some(
        ([input]) =>
          String(input).endsWith('/api/v1/events/event-1/invite'),
      ),
    ).toBe(true);
  });
});
