import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import RequireSession from '../components/RequireSession';
import { jsonResponse, mePayload } from '../test/fixtures';

function renderGate() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, retryDelay: 0, gcTime: 0 } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter
      >
        <RequireSession>
          <div>session-ready</div>
        </RequireSession>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('RequireSession', () => {
  it('bootstraps a session when no cookie exists', async () => {
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.includes('/api/v1/me')) {
          return jsonResponse(
            { error: { code: 'SESSION_REQUIRED', message: '需要会话' } },
            401,
          );
        }
        if (url.includes('/api/v1/session') && init?.method === 'POST') {
          return jsonResponse(mePayload);
        }
        return jsonResponse({ error: { message: 'not found' } }, 404);
      },
    );
    vi.stubGlobal('fetch', fetchMock);

    renderGate();

    expect(await screen.findByText('session-ready')).toBeInTheDocument();

    await waitFor(() => {
      const calls = fetchMock.mock.calls.map(([input, init]) => ({
        url: String(input),
        method: init?.method ?? 'GET',
      }));
      expect(
        calls.some(
          (call) =>
            call.url.includes('/api/v1/session') && call.method === 'POST',
        ),
      ).toBe(true);
    });
  });

  it('shows a retryable error when the backend cannot be reached', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockRejectedValue(new TypeError('Failed to fetch')),
    );

    renderGate();

    expect(
      await screen.findByText('暂时无法建立匿名会话'),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /重\s*试/ }),
    ).toBeInTheDocument();
  });
});
