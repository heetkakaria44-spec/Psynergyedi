import { apiRequest } from './apiClient';
import type {
  CheckIn,
  Intervention,
  Recommendation,
  RecommendationFeedbackPayload,
} from '../types';

export const interventionService = {
  async listInterventions(signal?: AbortSignal): Promise<Intervention[]> {
    const data = await apiRequest<Intervention[] | { interventions?: Intervention[] }>(
      '/interventions',
      { signal },
    );
    if (Array.isArray(data)) {
      return data;
    }
    return Array.isArray(data?.interventions) ? data.interventions : [];
  },

  completeIntervention(
    id: string,
    feedback?: string,
  ): Promise<{ detail?: string; status?: string; record_id?: string }> {
    return apiRequest(`/interventions/${id}/complete`, {
      method: 'POST',
      body: feedback ? { feedback } : undefined,
    });
  },

  async listRecommendations(signal?: AbortSignal): Promise<Recommendation[]> {
    const data = await apiRequest<Recommendation[] | { recommendations?: Recommendation[] }>(
      '/recommendations',
      { signal },
    );
    if (Array.isArray(data)) {
      return data;
    }
    return Array.isArray(data?.recommendations) ? data.recommendations : [];
  },

  submitRecommendationFeedback(
    id: string,
    payload: RecommendationFeedbackPayload,
  ): Promise<{ detail?: string; helpful?: boolean }> {
    return apiRequest(`/recommendations/${id}/feedback`, {
      method: 'POST',
      body: payload,
    });
  },

  async listCheckins(signal?: AbortSignal): Promise<CheckIn[]> {
    const data = await apiRequest<CheckIn[] | { checkins?: CheckIn[] }>('/checkins', { signal });
    if (Array.isArray(data)) {
      return data;
    }
    return Array.isArray(data?.checkins) ? data.checkins : [];
  },

  createCheckin(payload: {
    notes?: string;
    mood_score?: number;
    stress_level?: number;
    goal_progress?: string;
  }): Promise<CheckIn> {
    return apiRequest<CheckIn>('/checkins', {
      method: 'POST',
      body: payload,
    });
  },

  updateCheckinPreferences(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return apiRequest<Record<string, unknown>>('/checkins/preferences', {
      method: 'PATCH',
      body: payload,
    });
  },
};
