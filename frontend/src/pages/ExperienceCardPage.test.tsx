import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RequireSession from '../components/RequireSession';
import ExperienceCardPage from './ExperienceCardPage';
import { eventDetail, jsonResponse, mePayload } from '../test/fixtures';

const draftCard = {
  id: 'card-1',
  event_id: 'event-1',
  event_title: eventDetail.title,
  status: 'draft',
  title: eventDetail.title,
  noticed: '规则生成的事实',
  inference: '规则生成的推测',
  feeling_expectation: '',
  new_info: '',
  open_questions: '还有哪些信息不知道？',
  helpful_action: '',
  takeaway: '',
  next_action: '',
  field_sources: { noticed: 'rules', inference: 'rules', open_questions: 'rules' },
  shared_refs: [],
  shared_context: [],
  invalid_shared_refs: [],
  shared_reflection_decision: null,
  shared_reflection_note: '',
  allow_long_term: false,
  generation_mode: 'rules',
  is_ai_generated: false,
  label: '规则草稿 · 非 AI 分析',
  confirmed_at: null,
  saved_at: null,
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
          initialEntries={['/events/event-1/card']}
        >
          <Routes>
            <Route
              path="/events/:eventId/card"
              element={
                <RequireSession>
                  <ExperienceCardPage />
                </RequireSession>
              }
            />
            <Route path="/events/:eventId" element={<div>event-detail</div>} />
            <Route path="/insights" element={<div>insights-page</div>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </AntApp>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('ExperienceCardPage', () => {
  it('edits a rule draft and saves only with explicit long-term consent', async () => {
    const user = userEvent.setup();
    const state = {
      patchBody: null as Record<string, unknown> | null,
      saveBody: null as Record<string, unknown> | null,
      headers: null as Headers | null,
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
            event_title: eventDetail.title,
            event_purpose: eventDetail.purpose,
            role: 'owner',
            estimated_minutes: 15,
            invite_status: null,
            invite_expires_at: null,
            participant_active: false,
            participant_left: false,
            partner_shared_available: false,
            me: {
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
            },
            partner_shared: null,
          });
        }
        if (url.endsWith('/api/v1/events/event-1/experience-cards')) {
          return jsonResponse({ items: [draftCard] });
        }
        if (url.endsWith('/api/v1/events/event-1/zhihu-references')) {
          return jsonResponse({ items: [] });
        }
        if (url.endsWith('/api/v1/events/event-1/diff')) {
          return jsonResponse({
            event_id: 'event-1',
            event_title: eventDetail.title,
            role: 'owner',
            status: 'partial',
            generated_by: 'rules',
            label: '规则对照 · 非 AI 分析',
            disclaimer: '不是 AI 判断',
            fields: [
              {
                key: 'memory',
                label: '我记得的经过',
                owner_text: 'A 记忆',
                participant_text: 'B 分享的虚构记忆',
                state: 'both',
                exact_same: false,
              },
            ],
            observations: [],
            open_questions: [],
            owner_shared_at: null,
            participant_shared_at: '2026-11-26T10:00:00+00:00',
          });
        }
        if (
          url.endsWith('/api/v1/experience-cards/card-1') &&
          method === 'PATCH'
        ) {
          state.patchBody = JSON.parse(String(init?.body)) as Record<
            string,
            unknown
          >;
          state.headers = new Headers(init?.headers as HeadersInit);
          return jsonResponse({ ...draftCard, takeaway: '我确认的收获' });
        }
        if (
          url.endsWith('/api/v1/experience-cards/card-1/save') &&
          method === 'POST'
        ) {
          state.saveBody = JSON.parse(String(init?.body)) as Record<
            string,
            unknown
          >;
          return jsonResponse({
            ...draftCard,
            status: 'saved',
            takeaway: '我确认的收获',
            allow_long_term: true,
          });
        }
        return jsonResponse({ error: { message: 'not found' } }, 404);
      },
    );
    vi.stubGlobal('fetch', fetchMock);
    renderPage();

    expect(await screen.findByText('这个事件的经验卡')).toBeInTheDocument();
    await user.click(
      screen.getByRole('button', { name: new RegExp(eventDetail.title) }),
    );

    const takeaway = screen.getByPlaceholderText(/只有你自己确认的内容/);
    await user.type(takeaway, '我确认的收获');
    const sharedCheckbox = screen.getByRole('checkbox', {
      name: /我记得的经过/,
    });
    await user.click(sharedCheckbox);
    await user.click(screen.getByRole('button', { name: /愿意更新自己的看法/ }));
    await user.click(screen.getByRole('checkbox', { name: /允许这张经验卡/ }));
    await user.click(screen.getByRole('button', { name: /保存经验卡/ }));

    await waitFor(() => {
      expect(state.patchBody?.takeaway).toBe('我确认的收获');
    });
    expect(state.patchBody?.shared_refs).toEqual(['memory']);
    expect(state.patchBody?.shared_reflection_decision).toBe('update');
    expect(state.saveBody).toEqual({ allow_long_term: true });
    expect(state.headers?.get('X-CSRF-Token')).toBe('csrf-token-123');
  });
});
