import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RememberedPromptCard from './RememberedPromptCard';
import { jsonResponse, mePayload } from '../test/fixtures';

const promptPayload = {
  items: [
    {
      observation_id: 'obs-1',
      theme_label: '约定临时变化',
      prompt:
        '你之前提到过，在「约定临时变化」这件事上，你有一些自己的体会。这次也有类似的感觉吗，还是这次不一样？',
      source_cards: [
        {
          id: 'card-1',
          title: '第一件被取消的见面',
          event_id: 'event-old-1',
          takeaway: '临时取消让我担心自己不被重视。',
        },
        {
          id: 'card-2',
          title: '第二次改期',
          event_id: 'event-old-2',
          takeaway: '我会先往坏处想。',
        },
      ],
      based_on: 'rules',
      label: '规则提示 · 来自你确认过的经验卡',
      caveat: '它不代表这次情况相同，也不说明对方的想法。',
    },
  ],
  note: '这条提示来自你自己保存并确认过的经验卡。',
};

function renderCard() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  return render(
    <AntApp>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={['/events/event-1']}>
          <RememberedPromptCard eventId="event-1" />
        </MemoryRouter>
      </QueryClientProvider>
    </AntApp>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('RememberedPromptCard', () => {
  it('shows a confirmable prompt with its source cards', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/remembered-prompts/answers')) return jsonResponse([]);
        if (url.includes('/remembered-prompts')) return jsonResponse(promptPayload);
        return jsonResponse({ detail: 'not found' }, 404);
      }),
    );

    renderCard();

    expect(await screen.findByText(/这次也有类似的感觉吗/)).toBeInTheDocument();
    // 必须标注是规则，不是 AI 判断
    expect(screen.getByText('规则提示 · 非 AI 判断')).toBeInTheDocument();
    // 来源卡片可追溯
    expect(screen.getByText('第一件被取消的见面')).toBeInTheDocument();
    expect(screen.getByText('第二次改期')).toBeInTheDocument();
    // 四个可否定选项
    expect(screen.getByRole('button', { name: '这次也相似' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '这次不一样' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '先不确定' })).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: '不要再使用这条记忆' }),
    ).toBeInTheDocument();
  });

  it('records "这次不一样" and then stops asking', async () => {
    let answered = false;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      // 写操作前前端会先取 CSRF
      if (url.endsWith('/api/v1/session')) return jsonResponse(mePayload);
      if (url.includes('/remembered-prompts/answers')) {
        return jsonResponse(
          answered
            ? [
                {
                  id: 'ans-1',
                  event_id: 'event-1',
                  observation_id: 'obs-1',
                  theme_label: '约定临时变化',
                  decision: 'different',
                  decision_label: '这次不一样',
                  note: '',
                  source_cards: [],
                  created_at: '2026-12-06T10:00:00+00:00',
                  updated_at: '2026-12-06T10:00:00+00:00',
                },
              ]
            : [],
        );
      }
      if (url.includes('/remembered-prompts/obs-1')) {
        answered = true;
        expect(init?.method).toBe('POST');
        return jsonResponse({
          id: 'ans-1',
          event_id: 'event-1',
          observation_id: 'obs-1',
          theme_label: '约定临时变化',
          decision: 'different',
          decision_label: '这次不一样',
          note: '',
          source_cards: [],
          created_at: '2026-12-06T10:00:00+00:00',
          updated_at: '2026-12-06T10:00:00+00:00',
        });
      }
      if (url.includes('/remembered-prompts')) {
        return jsonResponse(answered ? { items: [], note: '' } : promptPayload);
      }
      return jsonResponse({ detail: 'not found' }, 404);
    });
    vi.stubGlobal('fetch', fetchMock);

    renderCard();
    const btn = await screen.findByRole('button', { name: '这次不一样' });
    await userEvent.click(btn);

    await waitFor(() => {
      expect(screen.getByText('这次已经回答过了')).toBeInTheDocument();
    });
    expect(screen.getByText(/约定临时变化 · 这次不一样/)).toBeInTheDocument();
  });

  it('stays silent when there is nothing to remind about', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/remembered-prompts/answers')) return jsonResponse([]);
        if (url.includes('/remembered-prompts')) {
          return jsonResponse({ items: [], note: '暂时没有相关的观察。' });
        }
        return jsonResponse({ detail: 'not found' }, 404);
      }),
    );

    const { container } = renderCard();
    // 不给用户增加噪音：无提示且无历史时不渲染卡片
    await waitFor(() => {
      expect(container.querySelector('.remembered-card')).toBeNull();
    });
  });

  it('reports a load failure without pretending it succeeded', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/remembered-prompts/answers')) return jsonResponse([]);
        return jsonResponse({ error: { code: 'X', message: '服务暂时不可用' } }, 500);
      }),
    );

    renderCard();
    expect(await screen.findByText('暂时无法读取之前的经验')).toBeInTheDocument();
  });
});