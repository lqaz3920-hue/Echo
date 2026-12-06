import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import RequireSession from '../components/RequireSession';
import EventNewPage from './EventNewPage';
import { demoEvent } from '../demo/examples';
import { eventDetail, jsonResponse, mePayload } from '../test/fixtures';

function renderNewPage(path = '/events/new') {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter
        initialEntries={[path]}
      >
        <Routes>
          <Route
            path="/events/new"
            element={
              <RequireSession>
                <EventNewPage />
              </RequireSession>
            }
          />
          <Route path="/events/:eventId" element={<div>event-detail-page</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  const fetchMock = vi.fn(
    async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (
        url.includes('/api/v1/me') ||
        (url.includes('/api/v1/session') && init?.method === 'POST')
      ) {
        return jsonResponse(mePayload);
      }
      if ((url.endsWith('/api/v1/events') || url.endsWith('/api/v1/demo/events')) && init?.method === 'POST') {
        return jsonResponse(eventDetail, 201);
      }
      return jsonResponse({ error: { message: 'not found' } }, 404);
    },
  );
  vi.stubGlobal('fetch', fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('EventNewPage', () => {
  it('fills the demo fields by clicking the examples and keeps changes when filling the remaining fields', async () => {
    const user = userEvent.setup();
    renderNewPage('/events/new?demo=1');

    await user.click(await screen.findByRole('button', { name: /填入示例.*约好周末见面/ }));
    const title = screen.getByRole('textbox', { name: '事件名称' });
    expect(title).toHaveValue(demoEvent.title);
    await user.clear(title);
    await user.type(title, '改过的虚构标题');
    await user.click(screen.getByRole('button', { name: '一键填入空白项' }));
    expect(title).toHaveValue('改过的虚构标题');
    expect(screen.getByRole('textbox', { name: '回看目的' })).toHaveValue(demoEvent.purpose);
    expect(screen.getByRole('textbox', { name: '当前感受' })).toHaveValue(demoEvent.feeling);
    await user.click(screen.getByRole('button', { name: '保存并生成回望卡' }));
    await screen.findByText('event-detail-page');
    expect(fetch).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/demo/events'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ ...demoEvent, title: '改过的虚构标题' }),
      }),
    );
  });

  it('creates an event with CSRF header and navigates to its detail page', async () => {
    const user = userEvent.setup();
    renderNewPage();

    await user.type(
      await screen.findByPlaceholderText('例如：约好周末见面，对方临时取消'),
      '一次没有回的消息',
    );
    await user.type(
      screen.getByPlaceholderText(/想理解自己的失落/),
      '想理解自己的反应。',
    );
    await user.type(
      screen.getByPlaceholderText(/失落、有点生气/),
      '有点失落，也有点生气。',
    );

    await user.click(
      screen.getByRole('button', { name: '保存并生成回望卡' }),
    );

    expect(await screen.findByText('event-detail-page')).toBeInTheDocument();

    const fetchMock = vi.mocked(fetch);
    const postCall = fetchMock.mock.calls.find(
      ([input, init]) =>
        String(input).endsWith('/api/v1/events') && init?.method === 'POST',
    );
    expect(postCall).toBeTruthy();

    const headers = new Headers(postCall?.[1]?.headers as HeadersInit);
    expect(headers.get('X-CSRF-Token')).toBe('csrf-token-123');

    const body = JSON.parse(String(postCall?.[1]?.body)) as {
      title: string;
      purpose: string;
      feeling: string;
      relationship_type: string | null;
    };
    expect(body.title).toBe('一次没有回的消息');
    expect(body.purpose).toBe('想理解自己的反应。');
    expect(body.feeling).toBe('有点失落，也有点生气。');
    expect(body.relationship_type).toBeNull();
  });

  it('shows validation messages instead of submitting empty content', async () => {
    const user = userEvent.setup();
    renderNewPage();

    await user.click(
      await screen.findByRole('button', { name: '保存并生成回望卡' }),
    );

    expect(
      await screen.findByText('请写一个简短的事件名称'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('请写下你希望通过这次回看理解什么'),
    ).toBeInTheDocument();

    const fetchMock = vi.mocked(fetch);
    const postCalls = fetchMock.mock.calls.filter(
      ([input, init]) =>
        String(input).endsWith('/api/v1/events') && init?.method === 'POST',
    );
    expect(postCalls).toHaveLength(0);
  });
});
