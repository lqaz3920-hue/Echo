import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RequireSession from '../components/RequireSession';
import ZhihuPage from './ZhihuPage';
import {
  eventDetail,
  jsonResponse,
  mePayload,
  metaPayload,
} from '../test/fixtures';

const emptySearch = {
  run_id: null,
  query: '',
  items: [],
  mode: 'mock',
  provider: '',
  label: '',
  result_count: 0,
  from_cache: false,
  searched_at: null,
  zhihu_consent: false,
  consent_policy_version: '2026-11-24',
};

const searchPayload = {
  run_id: 'zhihu-run-1',
  query: '朋友临时取消约定 怎么理解',
  items: [
    {
      title: 'Mock 示例：朋友临时取消约定',
      author: '模拟作者',
      url: null,
      summary: '这是 Mock 摘要，不是知乎真实内容。',
      content_type: 'MockArticle',
      vote_up_count: 0,
      edit_time: null,
      authority_level: null,
    },
  ],
  mode: 'mock',
  provider: 'local-mock',
  label: 'Mock 搜索结果 · 非真实知乎内容',
  result_count: 1,
  from_cache: false,
  searched_at: '2026-11-24T10:00:00+00:00',
  zhihu_consent: true,
  consent_policy_version: '2026-11-24',
};

function renderZhihuPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  return render(
    <AntApp>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={['/events/event-1/zhihu']}
        >
          <Routes>
            <Route
              path="/events/:eventId/zhihu"
              element={
                <RequireSession>
                  <ZhihuPage />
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
    searchBody: null as Record<string, unknown> | null,
    searchHeaders: null as Headers | null,
    scrubBody: null as Record<string, unknown> | null,
    searched: false,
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
      if (url.endsWith('/api/v1/events/event-1/zhihu/scrub')) {
        state.scrubBody = JSON.parse(String(init?.body)) as Record<
          string,
          unknown
        >;
        return jsonResponse({
          scrubbed_query: '朋友临时取消约定 怎么理解',
          changed: true,
          removed: ['手机号'],
          warnings: ['已移除可能的手机号。'],
        });
      }
      if (url.endsWith('/api/v1/events/event-1/zhihu-search')) {
        if (method === 'POST') {
          state.searchBody = JSON.parse(String(init?.body)) as Record<
            string,
            unknown
          >;
          state.searchHeaders = new Headers(init?.headers as HeadersInit);
          state.searched = true;
          return jsonResponse(searchPayload);
        }
        return jsonResponse(state.searched ? searchPayload : emptySearch);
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

describe('ZhihuPage', () => {
  it('scrubs the query, requires consent and renders mock results honestly', async () => {
    const user = userEvent.setup();
    const { fetchMock, state } = installFetchMock();
    renderZhihuPage();

    expect(await screen.findByText('当前为 Mock 搜索')).toBeInTheDocument();
    const input = screen.getByPlaceholderText('例如：朋友临时取消约定 怎么理解');
    await user.type(input, '朋友临时取消约定 13800138000 怎么理解');
    await user.click(screen.getByRole('button', { name: /检查并脱敏/ }));

    expect(await screen.findByText('将发送的关键词')).toBeInTheDocument();
    expect(state.scrubBody?.query).toContain('13800138000');
    const scrubbedInput = screen.getByDisplayValue('朋友临时取消约定 怎么理解');
    expect(scrubbedInput).toBeInTheDocument();

    const checkbox = screen.getByRole('checkbox');
    await user.click(checkbox);
    await user.click(screen.getByRole('button', { name: /搜索知乎/ }));

    expect(
      await screen.findByText('Mock 搜索结果 · 非真实知乎内容'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Mock 示例：朋友临时取消约定'),
    ).toBeInTheDocument();
    expect(screen.getByText('Mock 数据，无真实链接')).toBeInTheDocument();
    expect(screen.getByText(/其他人的经历仅供参考/)).toBeInTheDocument();

    expect(state.searchBody).toEqual({
      query: '朋友临时取消约定 怎么理解',
      consent: true,
    });
    expect(state.searchHeaders?.get('X-CSRF-Token')).toBe('csrf-token-123');
    expect(
      fetchMock.mock.calls.some(
        ([input]) =>
          String(input).endsWith('/api/v1/events/event-1/zhihu-search'),
      ),
    ).toBe(true);
  });
});
