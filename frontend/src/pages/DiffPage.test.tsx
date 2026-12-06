import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import DiffPage from './DiffPage';
import { jsonResponse, mePayload } from '../test/fixtures';

function renderDiff() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  return render(
    <AntApp>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={['/events/event-1/diff']}>
          <Routes>
            <Route path="/events/:eventId/diff" element={<DiffPage />} />
            <Route
              path="/events/:eventId/together"
              element={<div>together-page</div>}
            />
            <Route
              path="/events/:eventId/card"
              element={<div>card-page</div>}
            />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </AntApp>,
  );
}

const diffPayload = {
  event_id: 'event-1',
  event_title: '约好周末见面，对方临时取消',
  role: 'owner',
  status: 'ready',
  generated_by: 'rules',
  label: '规则对照 · 非 AI 分析',
  disclaimer: '这是基于双方明确分享字段的规则对照，不是 AI 判断。',
  fields: [
    {
      key: 'memory',
      label: '我记得的经过',
      owner_text: '我记得她当天取消了见面。',
      participant_text: '那天家里突然有急事，只来得及临时取消。',
      state: 'both',
      exact_same: false,
    },
    {
      key: 'known_info',
      label: '当时我知道的信息',
      owner_text: '我知道我们约好了。',
      participant_text: '我知道约好了，但没来得及说家里的事。',
      state: 'both',
      exact_same: false,
    },
  ],
  observations: [],
  open_questions: [],
  owner_shared_at: '2026-11-28T10:00:00+00:00',
  participant_shared_at: '2026-11-28T10:01:00+00:00',
  has_own_version: true,
  partner_shared_available: true,
  partner_content_locked: false,
};

const understandingPayload = {
  event_id: 'event-1',
  role: 'owner',
  status: 'ready',
  generated_by: 'rules',
  label: '规则提示 · 非 AI 判断',
  disclaimer: '这不是事实判断。',
  card: {
    hypothesis_id: 'hyp-1',
    hypothesis_name: '当时出现了你不知道的压力',
    hypothesis_description: '对方可能遇到了临时安排。',
    partner_field: 'memory',
    partner_label: '我记得的经过',
    partner_text: '那天家里突然有急事，只来得及临时取消。',
    partner_shared_at: '2026-11-28T10:01:00+00:00',
    matched_terms: ['临时', '急事'],
    basis: '这只说明值得核对，不代表这个解释已经被证实。',
  },
  revision: 'a'.repeat(64),
  decision: null,
  note: '',
  decided_at: null,
  stale: false,
  has_own_version: true,
  partner_shared_available: true,
  message: '',
};

const reflectionsPayload = {
  event_id: 'event-1',
  generated_by: 'rules',
  label: '规则提示 · 非 AI 判断',
  disclaimer: '候选关联。',
  status: 'ready',
  has_own_version: true,
  partner_shared_available: true,
  items: [
    {
      hypothesis: {
        id: 'hyp-1',
        name: '当时出现了你不知道的压力',
        description: '对方可能遇到了临时安排。',
        why_compatible: '不矛盾。',
        missing_info: '缺少细节。',
        gentle_question: '方便说说吗？',
        order_index: 0,
      },
      partner_match: {
        hypothesis_id: 'hyp-1',
        hypothesis_name: '当时出现了你不知道的压力',
        hypothesis_description: '对方可能遇到了临时安排。',
        partner_field: 'memory',
        partner_label: '我记得的经过',
        partner_text: '那天家里突然有急事，只来得及临时取消。',
        partner_shared_at: '2026-11-28T10:01:00+00:00',
        matched_terms: ['临时'],
        basis: '值得核对。',
      },
      decision: null,
      note: '',
      updated_at: null,
    },
  ],
  message: '',
};

afterEach(() => {
  window.localStorage.clear();
  vi.unstubAllGlobals();
});

describe('DiffPage', () => {
  it('shows one understanding card first, then collapsible versions', async () => {
    const user = userEvent.setup();
    const state = {
      decisionBody: null as Record<string, unknown> | null,
    };
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = (init?.method ?? 'GET').toUpperCase();
        if (url.endsWith('/api/v1/session') && method === 'POST') {
          return jsonResponse(mePayload);
        }
        if (url.endsWith('/api/v1/events/event-1/diff')) {
          return jsonResponse(diffPayload);
        }
        if (
          url.endsWith('/api/v1/events/event-1/understanding') &&
          method === 'GET'
        ) {
          return jsonResponse(understandingPayload);
        }
        if (
          url.endsWith('/api/v1/events/event-1/understanding') &&
          method === 'PUT'
        ) {
          state.decisionBody = JSON.parse(String(init?.body)) as Record<
            string,
            unknown
          >;
          return jsonResponse({
            ...understandingPayload,
            decision: 'unsure',
            note: '我还需要再想想',
          });
        }
        if (url.endsWith('/api/v1/events/event-1/hypothesis-reflections')) {
          return jsonResponse(reflectionsPayload);
        }
        return jsonResponse({ error: { message: 'not found' } }, 404);
      },
    );
    vi.stubGlobal('fetch', fetchMock);
    renderDiff();

    expect(await screen.findByText('值得重新看看的问题')).toBeInTheDocument();
    expect(
      screen.getAllByText('当时出现了你不知道的压力').length,
    ).toBeGreaterThan(0);
    expect(
      screen.getAllByText('那天家里突然有急事，只来得及临时取消。').length,
    ).toBeGreaterThan(0);
    expect(screen.getByText(/不代表这个解释已经被证实/)).toBeInTheDocument();
    expect(screen.getByText('双方版本')).toBeInTheDocument();
    expect(screen.queryByText(/阶段 [0-9]/)).not.toBeInTheDocument();

    const saveButton = screen.getByRole('button', {
      name: /保存笔记与当前判断/,
    });
    expect(saveButton).toBeDisabled();
    await user.click(screen.getByRole('button', { name: '查看原文' }));
    expect(
      await screen.findByText('对方明确分享的原文'),
    ).toBeInTheDocument();
    expect(
      screen.getAllByText('那天家里突然有急事，只来得及临时取消。').length,
    ).toBeGreaterThan(0);
    await user.click(screen.getByRole('button', { name: /关\s*闭/ }));

    await user.click(screen.getByRole('button', { name: '我还不确定' }));
    expect(state.decisionBody).toBeNull();
    await user.type(screen.getByRole('textbox', { name: '判断笔记' }), '我还需要再想想');
    await user.click(saveButton);
    await waitFor(() => {
      expect(state.decisionBody).toEqual({
        decision: 'unsure',
        note: '我还需要再想想',
        expected_revision: understandingPayload.revision,
      });
    });

    expect(
      screen.getByText('我想问对方一个问题'),
    ).toBeInTheDocument();
    expect(screen.getByText('我暂时不想继续')).toBeInTheDocument();
    expect(screen.getByText('我想记录自己的收获')).toBeInTheDocument();
  });

  it('reopens a saved question and lets the user remove it', async () => {
    const user = userEvent.setup();
    window.localStorage.setItem('ur-question-draft:event-1', '这是我昨天保存的问题。');
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith('/diff')) return jsonResponse(diffPayload);
      if (url.endsWith('/understanding')) return jsonResponse(understandingPayload);
      if (url.endsWith('/hypothesis-reflections')) return jsonResponse(reflectionsPayload);
      if (url.endsWith('/session')) return jsonResponse(mePayload);
      return jsonResponse({}, 404);
    }));

    renderDiff();
    const draft = await screen.findByRole('textbox', { name: '问题草稿' });
    expect(draft).toHaveValue('这是我昨天保存的问题。');
    await user.click(screen.getByRole('button', { name: '删除本机草稿' }));
    expect(draft).toHaveValue('');
    expect(window.localStorage.getItem('ur-question-draft:event-1')).toBeNull();
  });

  it('distinguishes a request failure from insufficient information and recovers', async () => {
    const user = userEvent.setup();
    let understandingRequests = 0;
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith('/diff')) return jsonResponse(diffPayload);
      if (url.endsWith('/understanding')) {
        understandingRequests += 1;
        return understandingRequests === 1 ? jsonResponse({}, 503) : jsonResponse(understandingPayload);
      }
      if (url.endsWith('/hypothesis-reflections')) return jsonResponse(reflectionsPayload);
      if (url.endsWith('/session')) return jsonResponse(mePayload);
      return jsonResponse({}, 404);
    }));

    renderDiff();
    expect(await screen.findByText('暂时无法读取理解变化卡')).toBeInTheDocument();
    expect(screen.queryByText('这次没有强行给出关联')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /^重\s*试$/ }));
    expect(await screen.findByText('这条信息改变了你的想法吗？')).toBeInTheDocument();
  });

  it('does not invent a link when information is insufficient', async () => {
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = (init?.method ?? 'GET').toUpperCase();
        if (url.endsWith('/api/v1/session') && method === 'POST') {
          return jsonResponse(mePayload);
        }
        if (url.endsWith('/api/v1/events/event-1/diff')) {
          return jsonResponse(diffPayload);
        }
        if (url.endsWith('/api/v1/events/event-1/understanding')) {
          return jsonResponse({
            ...understandingPayload,
            status: 'insufficient',
            card: null,
            message:
              '双方目前分享的信息还不足以关联到你之前的推测。你也可以自己选择想核对的内容。',
          });
        }
        if (url.endsWith('/api/v1/events/event-1/hypothesis-reflections')) {
          return jsonResponse({
            ...reflectionsPayload,
            status: 'ready',
            items: [],
          });
        }
        return jsonResponse({ error: { message: 'not found' } }, 404);
      },
    );
    vi.stubGlobal('fetch', fetchMock);
    renderDiff();

    expect(
      await screen.findByText('这次没有强行给出关联'),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/还不足以关联到你之前的推测/),
    ).toBeInTheDocument();
    expect(
      screen.queryByText('当时出现了你不知道的压力'),
    ).not.toBeInTheDocument();
  });
});
