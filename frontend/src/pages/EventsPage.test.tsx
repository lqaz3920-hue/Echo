import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import RequireSession from '../components/RequireSession';
import EventsPage from './EventsPage';
import { jsonResponse, mePayload } from '../test/fixtures';

const listPayload = {
  items: [
    {
      id: 'event-1',
      title: '约好周末见面，对方临时取消',
      relationship_type: '友情',
      purpose_preview: '想理解自己的失落，也想练习怎么表达。',
      created_at: '2026-11-23T10:00:00+00:00',
      updated_at: '2026-11-23T10:00:00+00:00',
    },
  ],
  total: 1,
};

function renderEventsPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter
        initialEntries={['/events']}
      >
        <Routes>
          <Route
            path="/events"
            element={
              <RequireSession>
                <EventsPage />
              </RequireSession>
            }
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (
        url.includes('/api/v1/me') ||
        (url.includes('/api/v1/session') && init?.method === 'POST')
      ) {
        return jsonResponse(mePayload);
      }
      if (url.endsWith('/api/v1/events')) {
        return jsonResponse(listPayload);
      }
      return jsonResponse({ error: { message: 'not found' } }, 404);
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('EventsPage', () => {
  it('lists events owned by the current anonymous session', async () => {
    renderEventsPage();

    expect(
      await screen.findByText('约好周末见面，对方临时取消'),
    ).toBeInTheDocument();
    expect(screen.getByText('共 1 个事件')).toBeInTheDocument();
    expect(screen.getByText('友情')).toBeInTheDocument();
    expect(screen.getByText(/匿名会话限制/)).toBeInTheDocument();
    expect(
      screen.getByRole('link', { name: /约好周末见面/ }),
    ).toHaveAttribute('href', '/events/event-1');
  });

  it('shows an honest empty state', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (
          url.includes('/api/v1/me') ||
          (url.includes('/api/v1/session') && init?.method === 'POST')
        ) {
          return jsonResponse(mePayload);
        }
        if (url.endsWith('/api/v1/events')) {
          return jsonResponse({ items: [], total: 0 });
        }
        return jsonResponse({ error: { message: 'not found' } }, 404);
      }),
    );

    renderEventsPage();

    expect(await screen.findByText(/还没有回看记录/)).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: '回看一件事' }),
    ).toBeInTheDocument();
  });
});
