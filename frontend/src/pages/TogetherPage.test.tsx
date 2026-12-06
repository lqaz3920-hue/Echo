import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RequireSession from '../components/RequireSession';
import TogetherPage from './TogetherPage';
import { jsonResponse, mePayload } from '../test/fixtures';

const emptyMe = {
  memory: '',
  known_info: '',
  feelings: '',
  hope: '',
  share_memory: false,
  share_known_info: false,
  share_feelings: false,
  share_hope: false,
  shared_at: null,
  updated_at: null,
};

function renderTogether() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  return render(
    <AntApp>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={['/events/event-1/together']}
        >
          <Routes>
            <Route
              path="/events/:eventId/together"
              element={
                <RequireSession>
                  <TogetherPage />
                </RequireSession>
              }
            />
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

describe('TogetherPage', () => {
  it('saves a private narrative and only shares selected fields', async () => {
    const user = userEvent.setup();
    const state = {
      narrativeBody: null as Record<string, unknown> | null,
      sharingBody: null as Record<string, unknown> | null,
      sharingHeaders: null as Headers | null,
    };
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = (init?.method ?? 'GET').toUpperCase();
        if (url.endsWith('/api/v1/session') && method === 'POST') {
          return jsonResponse(mePayload);
        }
        if (url.endsWith('/api/v1/events/event-1/together')) {
          return jsonResponse({
            event_id: 'event-1',
            event_title: '约好周末见面，对方临时取消',
            event_purpose: '想理解自己的失落，也想练习怎么表达。',
            role: 'owner',
            estimated_minutes: 15,
            invite_status: 'accepted',
            invite_expires_at: '2026-12-03T10:00:00+00:00',
            participant_active: true,
            participant_left: false,
            partner_shared_available: true,
            me: emptyMe,
            partner_shared: {
              memory: null,
              known_info: '对方愿意分享的信息',
              feelings: null,
              hope: null,
              shared_at: '2026-11-26T10:00:00+00:00',
            },
          });
        }
        if (url.endsWith('/api/v1/events/event-1/share-prefill')) {
          return jsonResponse({
            event_id: 'event-1',
            exists: false,
            narrative_excerpt: '',
            event_feeling: '',
            items: [],
            hypotheses: [],
            note: '',
          });
        }
        if (
          url.endsWith('/api/v1/events/event-1/participant-narrative') &&
          method === 'PUT'
        ) {
          state.narrativeBody = JSON.parse(String(init?.body)) as Record<
            string,
            unknown
          >;
          return jsonResponse({
            ...emptyMe,
            hope: '我希望被听见的部分',
            updated_at: '2026-11-26T10:10:00+00:00',
          });
        }
        if (
          url.endsWith('/api/v1/events/event-1/sharing') &&
          method === 'PUT'
        ) {
          state.sharingBody = JSON.parse(String(init?.body)) as Record<
            string,
            unknown
          >;
          state.sharingHeaders = new Headers(init?.headers as HeadersInit);
          return jsonResponse({
            ...emptyMe,
            hope: '我希望被听见的部分',
            share_hope: true,
            shared_at: '2026-11-26T10:11:00+00:00',
            updated_at: '2026-11-26T10:10:00+00:00',
          });
        }
        return jsonResponse({ error: { message: 'not found' } }, 404);
      },
    );
    vi.stubGlobal('fetch', fetchMock);
    renderTogether();

    expect(await screen.findByText('我的版本')).toBeInTheDocument();
    expect(screen.getByText('对方愿意分享的信息')).toBeInTheDocument();
    expect(screen.queryByText('对方的私人感受')).not.toBeInTheDocument();

    const hopeField = screen.getByPlaceholderText(/你希望被听见的部分/);
    await user.type(hopeField, '我希望被听见的部分');
    await user.click(screen.getByRole('button', { name: /保存我的版本/ }));

    await waitFor(() => {
      expect(state.narrativeBody).toEqual({
        memory: '',
        known_info: '',
        feelings: '',
        hope: '我希望被听见的部分',
      });
    });

    const hopeCheckbox = screen.getByRole('checkbox', {
      name: /我希望对方了解的内容/,
    });
    await user.click(hopeCheckbox);
    await user.click(
      screen.getByRole('button', { name: /预览并确认分享/ }),
    );

    await waitFor(() => {
      expect(state.sharingBody).toEqual({
        share_memory: false,
        share_known_info: false,
        share_feelings: false,
        share_hope: true,
      });
    });
    expect(state.sharingHeaders?.get('X-CSRF-Token')).toBe('csrf-token-123');
    expect(await screen.findByText(/对方将看到/)).toBeInTheDocument();
    expect(screen.getAllByText('我希望被听见的部分').length).toBeGreaterThan(0);
  });
});


describe('TogetherPage 复用单人整理', () => {
  it('prefills a draft from prior material without saving or sharing it', async () => {
    const user = userEvent.setup();
    let putCalls = 0;
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = (init?.method ?? 'GET').toUpperCase();
        if (url.endsWith('/api/v1/session') && method === 'POST') {
          return jsonResponse(mePayload);
        }
        if (url.endsWith('/api/v1/events/event-1/together')) {
          return jsonResponse({
            event_id: 'event-1',
            event_title: '约好周末见面，对方临时取消',
            event_purpose: '想理解自己的失落。',
            role: 'owner',
            estimated_minutes: 15,
            invite_status: 'accepted',
            invite_expires_at: null,
            participant_active: true,
            participant_left: false,
            partner_shared_available: false,
            me: emptyMe,
            partner_shared: null,
          });
        }
        if (url.endsWith('/api/v1/events/event-1/share-prefill')) {
          return jsonResponse({
            event_id: 'event-1',
            exists: true,
            narrative_excerpt: '对方当天临时取消了见面。',
            event_feeling: '有点失落。',
            items: [
              {
                category: 'fact',
                label: '我记得 / 我观察到的',
                text: '对方当天临时取消了见面。',
                source_excerpt: '对方当天临时取消了见面。',
              },
            ],
            hypotheses: [],
            note: '这些内容仍然只有你自己能看到。',
          });
        }
        if (method === 'PUT' || method === 'POST') {
          putCalls += 1;
        }
        return jsonResponse({ error: { message: 'not found' } }, 404);
      },
    );
    vi.stubGlobal('fetch', fetchMock);
    renderTogether();

    expect(
      await screen.findByText('你已经为这件事写过一些内容'),
    ).toBeInTheDocument();
    await user.click(
      screen.getByRole('button', { name: /从我之前的整理挑选/ }),
    );
    const targetButton = await screen.findByRole('button', {
      name: /^经\s*过$/,
    });
    await user.click(targetButton);

    expect(
      screen.getByDisplayValue(/我记得：对方当天临时取消了见面。/),
    ).toBeInTheDocument();
    expect(putCalls).toBe(0);
    expect(screen.getAllByText(/尚未分享/).length).toBeGreaterThan(0);
  });
});
