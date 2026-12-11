import { apiRequest } from './apiClient';
import type {
  BehaviourAnalyticsResponse,
  BehaviouralInsight,
  MoodAnalyticsResponse,
  WeeklySummaryResponse,
} from '../types';

interface MoodAnalyticsWire extends MoodAnalyticsResponse {
  dates?: string[];
  mood_scores?: Array<number | null>;
  stress_scores?: Array<number | null>;
  sleep_hours?: Array<number | null>;
  limitations?: string[];
}

interface BehaviourAnalyticsWire {
  insufficient_data?: boolean;
  message?: string;
  trend?: string | null;
  insights?: Array<string | BehaviouralInsight>;
  patterns?: Array<Record<string, unknown>>;
  supporting_data?: {
    observations_count?: number;
    descriptive_statistics?: Record<string, unknown>;
    associations?: Record<string, unknown>;
  };
  limitations?: string[];
  data_limitations?: string[];
  sleep_mood_correlation?: string | null;
  stress_patterns?: Array<Record<string, unknown>>;
  assessment_history?: BehaviourAnalyticsResponse['assessment_history'];
  intervention_completion_count?: number;
}

interface WeeklySummaryWire extends WeeklySummaryResponse {
  observations_count?: number;
  weekly_metrics?: {
    distinct_days_logged?: number;
    average_mood?: number | null;
    average_stress?: number | null;
    average_sleep_hours?: number | null;
    mood_trend?: string | null;
  };
  limitations?: string[];
}

export const analyticsService = {
  async getMoodAnalytics(signal?: AbortSignal): Promise<MoodAnalyticsResponse> {
    const raw = await apiRequest<MoodAnalyticsWire>('/analytics/mood', { signal });

    let trends = raw.trends;
    if (!Array.isArray(trends) && Array.isArray(raw.dates)) {
      const dates = raw.dates;
      const moods = raw.mood_scores || [];
      const stresses = raw.stress_scores || [];
      const sleeps = raw.sleep_hours || [];
      trends = dates.map((date, idx) => ({
        date,
        score: moods[idx] ?? undefined,
        stress_level: stresses[idx] ?? undefined,
        sleep_hours: sleeps[idx] ?? undefined,
      }));
    }

    const totalEntries = raw.summary?.total_entries ?? trends?.length ?? 0;
    const insufficient =
      raw.insufficient_data !== undefined
        ? raw.insufficient_data
        : (trends?.length ?? 0) === 0 && totalEntries === 0;

    return {
      ...raw,
      trends: trends || [],
      insufficient_data: insufficient,
      message: raw.message || raw.limitations?.[0],
    };
  },

  async getBehaviourAnalytics(signal?: AbortSignal): Promise<BehaviourAnalyticsResponse> {
    const raw = await apiRequest<BehaviourAnalyticsWire>('/analytics/behaviour', { signal });

    const normalisedInsights: BehaviouralInsight[] = [];
    if (Array.isArray(raw.patterns) && raw.patterns.length > 0) {
      raw.patterns.forEach((p, idx) => {
        if (!p || typeof p !== 'object') return;
        const desc = typeof p.description === 'string' ? p.description : '';
        normalisedInsights.push({
          id: `pattern-${idx}`,
          insight_type: typeof p.type === 'string' ? p.type : 'pattern',
          title: typeof p.title === 'string' ? p.title : 'Behavioural Pattern',
          description: desc,
          summary: desc,
          supporting_data:
            p.supporting_data && typeof p.supporting_data === 'object'
              ? (p.supporting_data as Record<string, unknown>)
              : undefined,
        });
      });
    }
    if (normalisedInsights.length === 0 && Array.isArray(raw.insights)) {
      raw.insights.forEach((item, idx) => {
        if (typeof item === 'string') {
          normalisedInsights.push({
            id: `insight-${idx}`,
            insight_type: 'observation',
            title: 'Behavioural Observation',
            description: item,
            summary: item,
          });
        } else if (item && typeof item === 'object') {
          normalisedInsights.push(item);
        }
      });
    }

    const limitations = raw.data_limitations || raw.limitations || [];
    const obsCount = raw.supporting_data?.observations_count;
    const insufficient =
      raw.insufficient_data !== undefined
        ? raw.insufficient_data
        : obsCount !== undefined
          ? obsCount === 0 && normalisedInsights.length === 0
          : normalisedInsights.length === 0;

    return {
      insufficient_data: insufficient,
      message: raw.message || limitations[0],
      insights: normalisedInsights,
      sleep_mood_correlation: raw.sleep_mood_correlation,
      stress_patterns: raw.stress_patterns || raw.patterns,
      assessment_history: raw.assessment_history,
      intervention_completion_count: raw.intervention_completion_count,
      data_limitations: limitations,
    };
  },

  async getWeeklySummary(signal?: AbortSignal): Promise<WeeklySummaryResponse> {
    const raw = await apiRequest<WeeklySummaryWire>('/analytics/weekly-summary', { signal });
    const metrics = raw.weekly_metrics;
    const currentWeek =
      raw.current_week ||
      (metrics
        ? {
            average_mood: metrics.average_mood ?? null,
            average_stress: metrics.average_stress ?? null,
            average_sleep_hours: metrics.average_sleep_hours ?? null,
          }
        : undefined);

    const insights: BehaviouralInsight[] | undefined = Array.isArray(raw.insights)
      ? raw.insights.map((item, idx) =>
          typeof item === 'string'
            ? {
                id: `weekly-${idx}`,
                insight_type: 'weekly',
                title: 'Weekly Insight',
                description: item,
              }
            : item,
        )
      : undefined;

    const obs = raw.observations_count;
    const insufficient =
      raw.insufficient_data !== undefined
        ? raw.insufficient_data
        : obs !== undefined
          ? obs === 0
          : false;

    return {
      ...raw,
      current_week: currentWeek,
      insights,
      insufficient_data: insufficient,
      message: raw.message || raw.limitations?.[0],
    };
  },
};
