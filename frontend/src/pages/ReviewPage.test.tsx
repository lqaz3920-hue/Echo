import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RequireSession from '../components/RequireSession';
import ReviewPage from './ReviewPage';
import {
  analysisPayload,
  eventDetail,
  jsonResponse,
  mePayload,
  metaPayload,
} from '../test/fixtures';

const narrativeContent =
  '周五晚上，对方发消息说临时有事，取消了周六下午的见面。我猜对方可能不太在意这次见面。';

const emptyAnalysis = {
  run: null,
  items: [],
  stale: false,
  llm_consent: false,
  consent_policy_version: '2026-11-23',
  narrative_updated_at: '2026-11-23T10:00:00+00:00',
};

function renderReviewPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });

  return render(
    <AntApp>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={['/events/event-1/review']}
        >
          <Routes>
            <Route
              path="/events/:eventId/review"
              element={
                <RequireSession>
                  <ReviewPage />
                </RequireSession>
              }
            />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </AntApp>,
  );
}

function installFetchMock(initiallyGenerated = false) {
  const state = {
    generated: initiallyGenerated,
    narrative: narrativeContent,
    patchBody: null as Record<string, unknown> | null,
    patchHeaders: null as Headers | null,
    analysisBody: null as Record<string, unknown> | null,
    analysisHeaders: null as Headers | null,
    narrativeBody: null as Record<string, unknown> | null,
  };

  const fetchMock = vi.fn(
    async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = (init?.method ?? 'GET').toUpperCase();

      if (url.endsWith('/api/v1/session') && method === 'POST') {
        return jsonResponse(mePayload);
      }
      if (url.endsWith('/api/v1/meta')) {
        return jsonResponse(metaPayload);
      }
      if (url.endsWith('/api/v1/events/event-1')) {
        return jsonResponse(eventDetail);
      }
      if (url.endsWith('/api/v1/events/event-1/narrative')) {
        if (method === 'PUT') {
          state.narrativeBody = JSON.parse(String(init?.body)) as Record<
            string,
            unknown
          >;
          state.narrative = String(state.narrativeBody.content);
          return jsonResponse({
            content: state.narrative,
            exists: true,
            updated_at: '2026-11-23T10:10:00+00:00',
          });
        }
        return jsonResponse({
          content: state.narrative,
          exists: true,
          updated_at: '2026-11-23T10:00:00+00:00',
        });
      }
      if (url.endsWith('/api/v1/events/event-1/analysis')) {
        if (method === 'POST') {
          state.analysisBody = JSON.parse(String(init?.body)) as Record<
            string,
            unknown
          >;
          state.analysisHeaders = new Headers(init?.headers as HeadersInit);
          state.generated = true;
          return jsonResponse(analysisPayload);
        }
        return jsonResponse(state.generated ? analysisPayload : emptyAnalysis);
      }
      if (url.endsWith('/api/v1/analysis-items/item-fact') && method === 'PATCH') {
        state.patchBody = JSON.parse(String(init?.body)) as Record<
          string,
          unknown
        >;
        state.patchHeaders = new Headers(init?.headers as HeadersInit);
        return jsonResponse({
          ...analysisPayload.items[0],
          text: String(state.patchBody.text),
          user_edited: true,
        });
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

describe('ReviewPage', () => {
  it('requires consent and renders clearly labelled Mock analysis', async () => {
    const user = userEvent.setup();
    const { fetchMock, state } = installFetchMock(false);
    renderReviewPage();

    expect(await screen.findByDisplayValue(narrativeContent)).toBeInTheDocument();
    expect(await screen.findByText('当前为 Mock 演示模式')).toBeInTheDocument();

    await user.click(
      screen.getAllByRole('button', { name: '开始整理' })[0],
    );

    expect(await screen.findByText('生成整理前的确认')).toBeInTheDocument();
    const checkbox = screen.getByRole('checkbox');
    const confirm = screen.getByRole('button', { name: '同意并生成' });
    expect(confirm).toBeDisabled();

    await user.click(checkbox);
    expect(confirm).not.toBeDisabled();
    await user.click(confirm);

    expect(
      (await screen.findAllByText(/Mock 生成，非真实模型/)).length,
    ).toBeGreaterThan(0);
    expect(screen.getByText('事实')).toBeInTheDocument();
    expect(screen.getByText('推测')).toBeInTheDocument();
    expect(screen.getByText('期待')).toBeInTheDocument();
    expect(screen.getByText('未知')).toBeInTheDocument();

    const analysisCall = fetchMock.mock.calls.find(
      ([input, init]) =>
        String(input).endsWith('/api/v1/events/event-1/analysis') &&
        init?.method === 'POST',
    );
    expect(analysisCall).toBeTruthy();
    expect(state.analysisBody).toEqual({ consent: true });
    expect(state.analysisHeaders?.get('X-CSRF-Token')).toBe('csrf-token-123');
  });

  it('saves narrative edits with CSRF protection', async () => {
    const user = userEvent.setup();
    const { fetchMock, state } = installFetchMock(false);
    renderReviewPage();

    const editor = await screen.findByDisplayValue(narrativeContent);
    await user.clear(editor);
    await user.type(editor, '我补充了一段新的经过。');
    await user.click(
      screen.getByRole('button', { name: /保存事件经过/ }),
    );

    await waitFor(() => {
      expect(state.narrativeBody).toEqual({
        content: '我补充了一段新的经过。',
      });
    });
    const putCall = fetchMock.mock.calls.find(
      ([input, init]) =>
        String(input).endsWith('/api/v1/events/event-1/narrative') &&
        init?.method === 'PUT',
    );
    expect(putCall).toBeTruthy();
    const headers = new Headers(putCall?.[1]?.headers as HeadersInit);
    expect(headers.get('X-CSRF-Token')).toBe('csrf-token-123');
  });

  it('warns before regenerating over existing results', async () => {
    const user = userEvent.setup();
    installFetchMock(true);
    renderReviewPage();

    await screen.findByText(analysisPayload.items[0].text, undefined, {
      timeout: 10000,
    });
    await user.click(
      screen.getByRole('button', { name: /重新生成/ }),
    );

    expect(
      await screen.findByText('重新生成会替换当前结果'),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/当前所有分类以及你对分类的编辑都会被替换/),
    ).toBeInTheDocument();
  });

  it('edits an analysis item and marks it as user-edited', async () => {
    const user = userEvent.setup();
    const { fetchMock, state } = installFetchMock(true);
    renderReviewPage();

    await screen.findByText(analysisPayload.items[0].text, undefined, {
      timeout: 10000,
    });
    await user.click(
      screen.getAllByRole('button', { name: /编\s*辑/ })[0],
    );

    const editor = document.querySelector('.analysis-item-editing');
    expect(editor).toBeTruthy();
    const textarea = within(editor as HTMLElement).getByRole('textbox');
    await user.clear(textarea);
    await user.type(textarea, '这是我修改后的分类。');
    await user.click(
      within(editor as HTMLElement).getByRole('button', { name: /保\s*存/ }),
    );

    await waitFor(() => {
      expect(state.patchBody).toEqual({ text: '这是我修改后的分类。' });
    });
    expect(
      await screen.findByText('这是我修改后的分类。'),
    ).toBeInTheDocument();
    expect(state.patchHeaders?.get('X-CSRF-Token')).toBe('csrf-token-123');
    expect(
      fetchMock.mock.calls.some(
        ([input, init]) =>
          String(input).endsWith('/api/v1/analysis-items/item-fact') &&
          init?.method === 'PATCH',
      ),
    ).toBe(true);
  }, 15000);
});
