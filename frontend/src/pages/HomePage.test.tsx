import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { App as AntApp } from 'antd';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import HomePage from './HomePage';

const healthPayload = {
  status: 'ok',
  service: 'unfinished-relations-api',
  version: '0.6.0',
  environment: 'test',
  stage: 8,
  checks: { api: 'ok', database: 'ok', migration: 'not_applied' },
  timestamp: '2026-11-23T00:00:00+00:00',
};

const metaPayload = {
  app_name: 'unfinished-relations-api',
  project_name: '未完待续——在关系里，看见自己',
  api_version: 'v1',
  stage: 8,
  modes: { llm: 'mock', zhihu: 'mock', demo: true },
  features: {
    anonymous_session: true,
    event_capsule: true,
    csrf_protection: true,
    narrative_editor: true,
    llm_extraction: true,
    llm_consent: true,
    single_review: true,
    hypotheses: true,
    expression_check: true,
    zhihu_search: true,
    invite_flow: true,
    diff_view: true,
    experience_cards: true,
    zhihu_oauth: false,
  },
  storage: { database: 'sqlite', scope: 'local_development_only' },
  llm: {
    mode: 'mock',
    provider: 'OpenAI 兼容服务',
    model: 'mock-rules-v1',
    third_party: false,
    configured: true,
    policy_version: '2026-11-23',
  },
  disclaimers: ['示例免责声明'],
};

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0 },
    },
  });

  return render(
    <AntApp><QueryClientProvider client={queryClient}>
      <MemoryRouter
        initialEntries={['/']}
      >
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/events" element={<div>events-page</div>} />
          <Route path="/events/new" element={<div>event-new-page</div>} />
          <Route path="/events/demo-event/diff" element={<div>demo-diff-page</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider></AntApp>,
  );
}

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith('/health')) {
        return new Response(JSON.stringify(healthPayload), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      if (url.includes('/api/v1/meta')) {
        return new Response(JSON.stringify(metaPayload), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      if (url.endsWith('/api/v1/session')) {
        return new Response(JSON.stringify({ csrf_token: 'test-csrf' }));
      }
      if (url.endsWith('/api/v1/demo/seed') && init?.body === '{"variant":"candidate"}') {
        return new Response(JSON.stringify({ path: '/events/demo-event/diff', label: '预置虚构演示' }));
      }
      return new Response(JSON.stringify({ error: { message: 'not found' } }), {
        status: 404,
        headers: { 'Content-Type': 'application/json' },
      });
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('HomePage', () => {
  it('shows the core message, three entries and backend status', async () => {
    renderPage();

    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
      /每段关系的经历/,
    );
    expect(screen.getByText('共同回看')).toBeInTheDocument();
    expect(screen.getByText('我的关系经验')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/后端已连接/)).toBeInTheDocument();
    });
    expect(screen.getByText(/AI：Mock/)).toBeInTheDocument();
    expect(screen.getByText(/知乎：Mock/)).toBeInTheDocument();
    expect(
      screen.getByText(/匿名会话 · 评委体验版 · 仅使用虚构数据/),
    ).toBeInTheDocument();
    expect(screen.getByText('从看见自己，到留下收获')).toBeInTheDocument();
    expect(screen.queryByText(/阶段 [0-9]/)).not.toBeInTheDocument();
  });

  it('opens the candidate comparison directly from the judge entry in the hero', async () => {
    const user = userEvent.setup();
    renderPage();

    const entry = screen.getByRole('region', { name: '评委快速体验' });
    const shortcut = await within(entry).findByRole('button', { name: '加载候选关联演示' });
    expect(within(entry).getByText(/规则提示/)).toBeInTheDocument();
    await user.click(shortcut);

    expect(await screen.findByText('demo-diff-page')).toBeInTheDocument();
  });

  it('keeps the guided demo and hides preloaded results on the real deployment', async () => {
    const originalFetch = vi.mocked(fetch).getMockImplementation()!;
    vi.mocked(fetch).mockImplementation((resource, init) =>
      String(resource).includes('/api/v1/meta')
        ? Promise.resolve(new Response(JSON.stringify({
          ...metaPayload,
          modes: { llm: 'real', zhihu: 'real', demo: true },
          features: { ...metaPayload.features, demo_seeded_results: false },
        })))
        : originalFetch(resource, init),
    );
    renderPage();

    await screen.findByText('AI：真实接口');
    expect(screen.getByRole('button', { name: '开始完整演示' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '加载候选关联演示' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '加载信息不足演示' })).not.toBeInTheDocument();
  });

  it('opens the real event capsule flow from the primary entry', async () => {
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getByRole('button', { name: '开始单人整理' }));

    expect(await screen.findByText('event-new-page')).toBeInTheDocument();
  });

  it('opens the event list from the header', async () => {
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getByRole('link', { name: '我的事件' }));

    expect(await screen.findByText('events-page')).toBeInTheDocument();
  });

  it('explains the two-person flow and links to events', async () => {
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getByRole('button', { name: '了解共同回看' }));

    expect(await screen.findByText('双人流程已开放')).toBeInTheDocument();
    expect(
      screen.getByText(/邀请链接不会包含你的私人叙述/),
    ).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '查看我的事件' }));
    expect(await screen.findByText('events-page')).toBeInTheDocument();
  });

  it('reveals a clearly labelled fictional example', async () => {
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getByRole('button', { name: '查看虚构示例' }));

    expect(
      await screen.findByText('虚构示例 · 非真实用户数据'),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/示例中的人物、事件和对话均为虚构/),
    ).toBeInTheDocument();
  });

  it('shows a friendly message when the backend is unreachable', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockRejectedValue(new TypeError('Failed to fetch')),
    );

    renderPage();

    expect(
      await screen.findByText('暂时连不上服务'),
    ).toBeInTheDocument();
  });
});
