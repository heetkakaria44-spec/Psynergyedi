import { afterEach, describe, expect, it, vi } from 'vitest';
import { analyticsService } from '../services/analyticsService';
import { assessmentService } from '../services/assessmentService';
import { chatService } from '../services/chatService';
import { interventionService } from '../services/interventionService';

describe('Frontend API contract adapters', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('unwraps wrapped assessments, history, and answer_options', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith('/assessments')) {
          return new Response(
            JSON.stringify({
              assessments: [
                {
                  assessment_type: 'phq9',
                  title: 'PHQ-9',
                  questions: ['Q1'],
                  answer_options: [{ value: 0, label: 'Not at all' }],
                },
              ],
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          );
        }
        return new Response(
          JSON.stringify({
            history: [
              {
                id: 'a1',
                assessment_type: 'phq9',
                score: 5,
                severity: 'mild',
                interpretation: 'Mild symptoms',
                requires_support: false,
                recommendations: [],
              },
            ],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }),
    );

    const defs = await assessmentService.listAssessments();
    expect(defs).toHaveLength(1);
    expect(defs[0].options?.[0]?.label).toBe('Not at all');

    const hist = await assessmentService.getHistory();
    expect(hist).toHaveLength(1);
    expect(hist[0].score).toBe(5);
  });

  it('unwraps wrapped interventions, recommendations, checkins, and chat sessions', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith('/interventions')) {
          return new Response(
            JSON.stringify({
              interventions: [
                {
                  id: 'breathing-paced',
                  title: 'Box Breathing',
                  description: 'Paced breathing',
                  category: 'breathing',
                  duration_minutes: 5,
                },
              ],
              total: 1,
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          );
        }
        if (url.endsWith('/recommendations')) {
          return new Response(
            JSON.stringify({
              recommendations: [
                {
                  id: 'r1',
                  intervention_id: 'breathing-paced',
                  title: 'Box Breathing',
                  description: 'Paced breathing',
                  category: 'breathing',
                },
              ],
              metadata: { recommendations_count: 1 },
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          );
        }
        if (url.endsWith('/checkins')) {
          return new Response(
            JSON.stringify({
              checkins: [{ id: 'c1', mood_score: 4, created_at: '2026-12-11T00:00:00Z' }],
              preferences: { enabled: true, frequency: 'daily' },
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          );
        }
        return new Response(
          JSON.stringify({
            sessions: [{ id: 's1', title: 'Exam stress', created_at: '2026-12-11T00:00:00Z' }],
            total: 1,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }),
    );

    expect(await interventionService.listInterventions()).toHaveLength(1);
    expect(await interventionService.listRecommendations()).toHaveLength(1);
    expect(await interventionService.listCheckins()).toHaveLength(1);
    expect(await chatService.listSessions()).toHaveLength(1);
  });

  it('converts analytics parallel arrays and preserves null observations', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith('/analytics/mood')) {
          return new Response(
            JSON.stringify({
              dates: ['2026-12-10', '2026-12-11'],
              mood_scores: [3, 4],
              stress_scores: [4, null],
              sleep_hours: [null, 7.5],
              emotion_distribution: { stressed: 1, calm: 1 },
              summary: { total_entries: 2, average_mood: 3.5 },
              limitations: ['Synthetic test note'],
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          );
        }
        if (url.endsWith('/analytics/behaviour')) {
          return new Response(
            JSON.stringify({
              trend: 'improving',
              insights: ['Mood improved slightly.'],
              patterns: [{ type: 'sleep_stress', title: 'Sleep Pattern', description: 'Better rest' }],
              supporting_data: { observations_count: 2 },
              limitations: ['Small sample'],
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          );
        }
        return new Response(
          JSON.stringify({
            observations_count: 2,
            summary: '2 days logged.',
            weekly_metrics: { average_mood: 3.5, average_stress: 4, average_sleep_hours: 7.5 },
            insights: ['Good consistency'],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }),
    );

    const mood = await analyticsService.getMoodAnalytics();
    expect(mood.insufficient_data).toBe(false);
    expect(mood.trends).toHaveLength(2);
    expect(mood.trends?.[0].sleep_hours).toBeUndefined();
    expect(mood.trends?.[1].sleep_hours).toBe(7.5);

    const behaviour = await analyticsService.getBehaviourAnalytics();
    expect(behaviour.insufficient_data).toBe(false);
    expect(behaviour.insights?.[0].title).toBe('Sleep Pattern');
    expect(behaviour.data_limitations).toEqual(['Small sample']);

    const weekly = await analyticsService.getWeeklySummary();
    expect(weekly.insufficient_data).toBe(false);
    expect(weekly.current_week?.average_mood).toBe(3.5);
  });
});
