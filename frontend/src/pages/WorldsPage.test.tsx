import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RequireSession from '../components/RequireSession';
import WorldsPage from './WorldsPage';
import {
  eventDetail,
  hypothesesPayload,
  jsonResponse,
  mePayload,
  metaPayload,
} from '../test/fixtures';

const narrativeContent =
  '周五晚上，对方发消息说临时有事，取消了周六下午的见面。我猜对方可能不太在意这次见面。';

const emptyHypotheses = {
  run: null,
  items: [],
  stale: false,
  llm_consent: false,
  consent_policy_version: '2026-11-23',
  narrative_updated_at: '2026-11-24T08:55:00+00:00',
};

function renderWorldsPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  return render(
    <AntApp>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={['/events/event-1/worlds']}
        >
          <Routes>
            <Route
              path="/events/:eventId/worlds"
              element={
                <RequireSession>
                  <WorldsPage />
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
        if (method === 'POST') {
          state.body = JSON.parse(String(init?.body)) as Record<string, unknown>;
          state.headers = new Headers(init?.headers as HeadersInit);
          state.generated = true;
          return jsonResponse(hypothesesPayload);
        }
        return jsonResponse(
          state.generated ? hypothesesPayload : emptyHypotheses,
        );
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

describe('WorldsPage', () => {
  it('requires consent, generates hypotheses and warns before replacing them', async () => {
    const user = userEvent.setup();
    const { fetchMock, state } = installFetchMock();
    renderWorldsPage();

    expect(await screen.findByText('当前为 Mock 演示模式')).toBeInTheDocument();
    await user.click(
      await screen.findByRole('button', { name: '生成可能世界' }),
    );

    expect(await screen.findByText('生成可能世界前的确认')).toBeInTheDocument();
    const checkbox = screen.getByRole('checkbox');
    const confirm = screen.getByRole('button', { name: '同意并生成' });
    expect(confirm).toBeDisabled();
    await user.click(checkbox);
    await user.click(confirm);

    expect(
      await screen.findByText('当时出现了你不知道的压力'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('这些是假设，不是事实'),
    ).toBeInTheDocument();
    expect(state.body).toEqual({ consent: true });
    expect(state.headers?.get('X-CSRF-Token')).toBe('csrf-token-123');
    expect(
      fetchMock.mock.calls.map(([input]) => String(input)),
    ).toContain('/api/v1/events/event-1/hypotheses');

    await user.click(
      screen.getByRole('button', { name: /重新生成/ }),
    );
    expect(
      await screen.findByText('重新生成会替换当前所有可能世界。'),
    ).toBeInTheDocument();
  });
});
