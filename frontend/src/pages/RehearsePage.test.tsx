import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RequireSession from '../components/RequireSession';
import RehearsePage from './RehearsePage';
import {
  eventDetail,
  expressionPayload,
  hypothesesPayload,
  jsonResponse,
  mePayload,
  metaPayload,
} from '../test/fixtures';

const narrativeContent =
  '周五晚上，对方发消息说临时有事，取消了周六下午的见面。';

function renderRehearsePage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  return render(
    <AntApp>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={['/events/event-1/rehearse']}
        >
          <Routes>
            <Route
              path="/events/:eventId/rehearse"
              element={
                <RequireSession>
                  <RehearsePage />
                </RequireSession>
              }
            />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </AntApp>,
  );
}

function installFetchMock() {
  const state = {
    generated: false,
    body: null as Record<string, unknown> | null,
    headers: null as Headers | null,
  };
  const emptyExpression = {
    check: null,
    llm_consent: false,
    consent_policy_version: '2026-11-23',
  };

  const fetchMock = vi.fn(
    async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = (init?.method ?? 'GET').toUpperCase();
      if (url.endsWith('/api/v1/session') && method === 'POST') {
        return jsonResponse(mePayload);
      }
      if (url.endsWith('/api/v1/meta')) return jsonResponse(metaPayload);
      if (url.endsWith('/api/v1/events/event-1')) {
        return jsonResponse(eventDetail);
      }
      if (url.endsWith('/api/v1/events/event-1/narrative')) {
        return jsonResponse({
          content: narrativeContent,
          exists: true,
          updated_at: '2026-11-24T08:55:00+00:00',
        });
      }
      if (url.endsWith('/api/v1/events/event-1/hypotheses')) {
        return jsonResponse(hypothesesPayload);
      }
      if (url.endsWith('/api/v1/events/event-1/expression-check')) {
        if (method === 'POST') {
          state.body = JSON.parse(String(init?.body)) as Record<string, unknown>;
          state.headers = new Headers(init?.headers as HeadersInit);
          state.generated = true;
          return jsonResponse(expressionPayload);
        }
        return jsonResponse(state.generated ? expressionPayload : emptyExpression);
      }
      return jsonResponse({ error: { message: 'not found' } }, 404);
    },
  );

  vi.stubGlobal('fetch', fetchMock);
  return { fetchMock, state };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('RehearsePage', () => {
  it('requires consent and renders structured expression feedback', async () => {
    const user = userEvent.setup();
    const { fetchMock, state } = installFetchMock();
    renderRehearsePage();

    expect(await screen.findByText('当前为 Mock 演示模式')).toBeInTheDocument();
    const editor = await screen.findByPlaceholderText(/你总是不提前说/);
    await user.type(editor, '你总是不在意我。');
    await user.click(screen.getByRole('button', { name: /生成表达反馈/ }));

    expect(await screen.findByText('表达反馈前的确认')).toBeInTheDocument();
    expect(
      screen.getByText(/当前可能世界摘要/),
    ).toBeInTheDocument();
    const checkbox = screen.getByRole('checkbox');
    const confirm = screen.getByRole('button', { name: '同意并生成' });
    expect(confirm).toBeDisabled();
    await user.click(checkbox);
    await user.click(confirm);

    expect(
      await screen.findByText('这是一次表达练习'),
    ).toBeInTheDocument();
    expect(screen.getByText('指责性表达')).toBeInTheDocument();
    expect(screen.getByText('对方的解释空间')).toBeInTheDocument();
    expect(screen.getByText(/可选改写建议/)).toBeInTheDocument();
    expect(state.body).toEqual({
      draft: '你总是不在意我。',
      consent: true,
    });
    expect(state.headers?.get('X-CSRF-Token')).toBe('csrf-token-123');
    expect(
      fetchMock.mock.calls.some(
        ([input, init]) =>
          String(input).endsWith('/api/v1/events/event-1/expression-check') &&
          init?.method === 'POST',
      ),
    ).toBe(true);
  });
});
