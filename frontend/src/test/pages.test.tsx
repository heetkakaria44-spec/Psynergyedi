import { MemoryRouter } from 'react-router-dom';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../App';
import { AuthProvider } from '../context/AuthContext';
import { setAccessToken } from '../services/apiClient';

async function loginAndGo(initialRoute: string, fetchHandler: (url: string, init?: RequestInit) => Response) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith('/auth/login')) {
        return new Response(
          JSON.stringify({
            access_token: 'tok',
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
            preferences: { onboarding_completed: true, journal_analysis_enabled: false },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return fetchHandler(url, init);
    }),
  );

  const user = userEvent.setup();
  render(
    <MemoryRouter initialEntries={['/login']}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  );

  await user.type(screen.getByLabelText(/Email address/i), 'amulya@example.com');
  await user.type(screen.getByLabelText(/^Password$/i), 'password123');
  await user.click(screen.getByRole('button', { name: /Sign in/i }));

  await waitFor(() => {
    expect(screen.getByText(/Welcome, Amulya/i)).toBeInTheDocument();
  });

  await user.click(screen.getByRole('link', { name: new RegExp(`^${initialRoute}$`, 'i') }));
  return user;
}

describe('Mood, Journal, and Assessments pages', () => {
  beforeEach(() => {
    setAccessToken(null);
    vi.restoreAllMocks();
  });

  it('validates and submits mood entries on Mood Tracker page', async () => {
    const moodPosts: unknown[] = [];
    const user = await loginAndGo('Mood Tracker', (url, init) => {
      if (url.includes('/dashboard')) {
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
      if (url.includes('/mood/summary')) {
        return new Response(
          JSON.stringify({
            total_entries: moodPosts.length,
            average_mood: moodPosts.length ? 4 : null,
            average_stress: moodPosts.length ? 3 : null,
            average_sleep_hours: moodPosts.length ? 7 : null,
            emotion_counts: moodPosts.length ? { calm: 1 } : {},
            latest_entry: null,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.includes('/mood') && init?.method === 'POST') {
        moodPosts.push(JSON.parse(String(init.body)));
        return new Response(
          JSON.stringify({
            id: 'm1',
            user_id: 'u1',
            score: 4,
            emotion: 'calm',
            sleep_hours: 7,
            stress_level: 3,
            created_at: new Date().toISOString(),
          }),
          { status: 201, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.includes('/mood')) {
        return new Response(JSON.stringify([]), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      return new Response('{}', { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /Record Mood Check-In/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /Save Mood Check-In/i }));
    await waitFor(() => {
      expect(moodPosts.length).toBe(1);
    });
  });

  it('creates and edits a journal entry on Journal page', async () => {
    const entries: Array<Record<string, unknown>> = [];
    const user = await loginAndGo('Journal', (url, init) => {
      if (url.includes('/dashboard')) {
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
      if (url.includes('/journal') && init?.method === 'POST') {
        const body = JSON.parse(String(init.body));
        const created = {
          id: 'j1',
          user_id: 'u1',
          title: body.title,
          content: body.content,
          emotion: body.emotion || null,
          created_at: new Date().toISOString(),
        };
        entries.push(created);
        return new Response(JSON.stringify(created), {
          status: 201,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      if (url.includes('/journal/j1') && init?.method === 'PATCH') {
        const body = JSON.parse(String(init.body));
        entries[0] = { ...entries[0], ...body };
        return new Response(JSON.stringify(entries[0]), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      if (url.includes('/journal')) {
        return new Response(JSON.stringify(entries), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      return new Response('{}', { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /Write New Entry/i })).toBeInTheDocument();
    });

    await user.type(screen.getByLabelText(/^Title$/i), 'Quiet morning');
    await user.type(screen.getByLabelText(/^Reflection$/i), 'Feeling grounded before class.');
    await user.click(screen.getByRole('button', { name: /Save Journal Entry/i }));

    await waitFor(() => {
      expect(screen.getAllByText('Quiet morning').length).toBeGreaterThan(0);
    });

    await user.click(screen.getByRole('button', { name: /Edit Quiet morning/i }));
    const titleInput = screen.getByLabelText(/^Title$/i);
    await user.clear(titleInput);
    await user.type(titleInput, 'Updated morning');
    await user.click(screen.getByRole('button', { name: /Save Changes/i }));

    await waitFor(() => {
      expect(screen.getAllByText('Updated morning').length).toBeGreaterThan(0);
    });
  });

  it('navigates PHQ-9 questionnaire questions and submits answers', async () => {
    const user = await loginAndGo('Assessments', (url, init) => {
      if (url.includes('/dashboard')) {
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
      if (url.endsWith('/assessments')) {
        return new Response(
          JSON.stringify([
            {
              assessment_type: 'phq9',
              title: 'PHQ-9 Wellness Questionnaire',
              description: 'Two-week mood reflection',
              questions: [],
            },
          ]),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/assessments/history')) {
        return new Response(JSON.stringify([]), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      if (url.endsWith('/assessments/phq9')) {
        return new Response(
          JSON.stringify({
            assessment_type: 'phq9',
            title: 'PHQ-9 Wellness Questionnaire',
            reporting_period: 'Over the last 2 weeks',
            questions: ['Question one', 'Question two'],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/assessments/phq9/submit') && init?.method === 'POST') {
        return new Response(
          JSON.stringify({
            assessment_type: 'phq9',
            score: 2,
            severity: 'minimal',
            interpretation: 'Non-diagnostic minimal range',
            requires_support: false,
            recommendations: [],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response('{}', { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    const startBtn = await screen.findByRole('button', { name: /Start PHQ9/i });
    await user.click(startBtn);

    expect(await screen.findByText('Question one')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Several days/i }));
    await user.click(screen.getByRole('button', { name: /Next/i }));

    expect(screen.getByText('Question two')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Several days/i }));
    await user.click(screen.getByRole('button', { name: /Submit Screening/i }));

    await waitFor(() => {
      expect(screen.getByText(/Non-diagnostic minimal range/i)).toBeInTheDocument();
    });
  });
});
