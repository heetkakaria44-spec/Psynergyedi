import { apiRequest } from './apiClient';
import type {
  BehaviourAnalyticsResponse,
  MoodAnalyticsResponse,
  WeeklySummaryResponse,
} from '../types';

export const analyticsService = {
  getMoodAnalytics(signal?: AbortSignal): Promise<MoodAnalyticsResponse> {
    return apiRequest<MoodAnalyticsResponse>('/analytics/mood', { signal });
  },

  getBehaviourAnalytics(signal?: AbortSignal): Promise<BehaviourAnalyticsResponse> {
    return apiRequest<BehaviourAnalyticsResponse>('/analytics/behaviour', { signal });
  },

  getWeeklySummary(signal?: AbortSignal): Promise<WeeklySummaryResponse> {
    return apiRequest<WeeklySummaryResponse>('/analytics/weekly-summary', { signal });
  },
};
