import { MemoryRouter } from 'react-router-dom';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../App';
import { AuthProvider } from '../context/AuthContext';
import { setAccessToken } from '../services/apiClient';

function renderWithRoute(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  );
}

describe('PSYNERGY AI Frontend', () => {
  beforeEach(() => {
    setAccessToken(null);
    vi.restoreAllMocks();
  });

  it('renders landing page with seven-agent architecture', () => {
    renderWithRoute('/');
    expect(screen.getByText(/Seven-Agent LangGraph Orchestration/i)).toBeInTheDocument();
    expect(screen.getByText(/1\. Emotional Support Agent/i)).toBeInTheDocument();
    expect(screen.getByText(/5\. Risk Detection Agent/i)).toBeInTheDocument();
    expect(screen.getByText(/7\. Personalisation Agent/i)).toBeInTheDocument();
  });

  it('redirects unauthenticated users from protected routes to login', () => {
    renderWithRoute('/dashboard');
    expect(screen.getByRole('heading', { name: /Welcome back/i })).toBeInTheDocument();
  });

  it('validates login and registration forms', async () => {
    const user = userEvent.setup();
    renderWithRoute('/login');

    await user.click(screen.getByRole('button', { name: /Sign in/i }));
    expect(screen.getByText(/Please enter a valid email address/i)).toBeInTheDocument();

    cleanup();
    renderWithRoute('/register');
    await user.type(screen.getByLabelText(/Full name/i), 'Amulya');
    await user.type(screen.getByLabelText(/Email address/i), 'amulya@example.com');
    await user.type(screen.getByLabelText(/^Password$/i), 'password123');
    await user.type(screen.getByLabelText(/Confirm password/i), 'different123');
    await user.click(screen.getByRole('button', { name: /Create account/i }));
    expect(screen.getByText(/Passwords do not match/i)).toBeInTheDocument();
  });

  it('logs in, renders dashboard empty state, and navigates to chat with agent details', async () => {
    const user = userEvent.setup();

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith('/auth/login')) {
        return new Response(
          JSON.stringify({
            access_token: 'test-token',
            token_type: 'bearer',
            user: { id: 'u1', name: 'Amulya', email: 'amulya@example.com' },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/users/me')) {
        return new Response(
          JSON.stringify({
            id: 'u1',
            name: 'Amulya',
            email: 'amulya@example.com',
            preferences: { onboarding_completed: true, voice_processing_consent: true },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/dashboard')) {
        return new Response(
          JSON.stringify({
            user: { name: 'Amulya' },
            mood_summary: {
              total_entries: 0,
              average_mood: null,
              average_stress: null,
              average_sleep_hours: null,
              emotion_counts: {},
              latest_entry: null,
            },
            mood_history: [],
            weekly_insights: [],
            recent_journal_entries: [],
            recent_assessments: [],
            recommendations: [],
            checkin_status: { completed_today: false },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/chat/sessions')) {
        return new Response(JSON.stringify({ sessions: [], total: 0 }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      if (url.endsWith('/chat/message') && init?.method === 'POST') {
        return new Response(
          JSON.stringify({
            session_id: 's1',
            message_id: 'm1',
            response: 'I hear that exams have felt heavy this week.',
            emotion: 'stress',
            agents_used: ['risk_detection', 'emotional_support'],
            safety: { level: 'low', requires_support: false },
            recommendations: [],
            sources: [],
            fallback_used: true,
            persisted: false,
            timestamp: new Date().toISOString(),
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response(JSON.stringify({ detail: 'Not found' }), {
        status: 404,
        headers: { 'Content-Type': 'application/json' },
      });
    });

    vi.stubGlobal('fetch', fetchMock);

    renderWithRoute('/login');
    await user.type(screen.getByLabelText(/Email address/i), 'amulya@example.com');
    await user.type(screen.getByLabelText(/^Password$/i), 'password123');
    await user.click(screen.getByRole('button', { name: /Sign in/i }));

    await waitFor(() => {
      expect(screen.getByText(/Welcome, Amulya/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/No mood entries yet/i)).toBeInTheDocument();

    // Navigate to AI Chat
    await user.click(screen.getByRole('link', { name: /Open AI Chat/i }));
    await waitFor(() => {
      expect(screen.getByText(/Start a supportive conversation/i)).toBeInTheDocument();
    });

    const input = screen.getByPlaceholderText(/Share what's on your mind/i);
    await user.type(input, 'Feeling stressed about exams');
    await user.click(screen.getByRole('button', { name: /Send/i }));

    await waitFor(() => {
      expect(screen.getByText(/I hear that exams have felt heavy this week\./i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Temporary conversation:/i)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /AI Processing Details/i }));
    expect(screen.getByText(/Risk Detection Agent/i)).toBeInTheDocument();
    expect(screen.getByText(/Emotional Support Agent/i)).toBeInTheDocument();
    expect(screen.getByText(/Limited-support fallback/i)).toBeInTheDocument();
  });

  it('handles voice microphone permission failure gracefully on Chat page', async () => {
    const user = userEvent.setup();
    setAccessToken('test-token');

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith('/auth/login') || url.endsWith('/users/me')) {
          return new Response(
            JSON.stringify({
              access_token: 'test-token',
              token_type: 'bearer',
              user: { id: 'u1', name: 'Amulya', email: 'amulya@example.com' },
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          );
        }
        if (url.endsWith('/dashboard')) {
          return new Response(
            JSON.stringify({
              user: { name: 'Amulya' },
              mood_summary: {
                total_entries: 0,
                average_mood: null,
                average_stress: null,
                average_sleep_hours: null,
                emotion_counts: {},
                latest_entry: null,
              },
              mood_history: [],
              weekly_insights: [],
              recent_journal_entries: [],
              recent_assessments: [],
              recommendations: [],
              checkin_status: { completed_today: false },
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          );
        }
        if (url.endsWith('/chat/sessions')) {
          return new Response(JSON.stringify({ sessions: [], total: 0 }), {
            status: 200,
            headers: { 'Content-Type': 'application/json' },
          });
        }
        return new Response(JSON.stringify([]), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }),
    );

    Object.defineProperty(globalThis.navigator, 'mediaDevices', {
      configurable: true,
      value: {
        getUserMedia: vi.fn().mockRejectedValue(new DOMException('Denied', 'NotAllowedError')),
      },
    });
    vi.stubGlobal('MediaRecorder', class {});

    // Sign in via LoginPage first so AuthContext user is populated
    renderWithRoute('/login');
    await user.type(screen.getByLabelText(/Email address/i), 'amulya@example.com');
    await user.type(screen.getByLabelText(/^Password$/i), 'password123');
    await user.click(screen.getByRole('button', { name: /Sign in/i }));

    await waitFor(() => {
      expect(screen.getByText(/Welcome, Amulya/i)).toBeInTheDocument();
    });

    await user.click(screen.getByRole('link', { name: /Open AI Chat/i }));
    const micBtn = await screen.findByRole('button', { name: /Record voice message/i });
    await user.click(micBtn);

    await waitFor(() => {
      expect(screen.getByText(/Microphone permission was denied/i)).toBeInTheDocument();
    });
  });
});
