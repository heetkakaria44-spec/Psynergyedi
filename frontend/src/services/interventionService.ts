import { apiRequest } from './apiClient';
import type {
  CheckIn,
  Intervention,
  Recommendation,
  RecommendationFeedbackPayload,
} from '../types';

export const interventionService = {
  listInterventions(signal?: AbortSignal): Promise<Intervention[]> {
    return apiRequest<Intervention[]>('/interventions', { signal });
  },

  completeIntervention(id: string): Promise<{ detail?: string; status?: string }> {
    return apiRequest(`/interventions/${id}/complete`, { method: 'POST' });
  },

  listRecommendations(signal?: AbortSignal): Promise<Recommendation[]> {
    return apiRequest<Recommendation[]>('/recommendations', { signal });
  },

  submitRecommendationFeedback(
    id: string,
    payload: RecommendationFeedbackPayload,
  ): Promise<{ detail?: string }> {
    return apiRequest(`/recommendations/${id}/feedback`, {
      method: 'POST',
      body: payload,
    });
  },

  listCheckins(signal?: AbortSignal): Promise<CheckIn[]> {
    return apiRequest<CheckIn[]>('/checkins', { signal });
  },

  createCheckin(payload: { notes?: string; mood_score?: number; goal_progress?: string }): Promise<CheckIn> {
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
