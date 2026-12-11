import { apiRequest } from './apiClient';
import type { MoodCreatePayload, MoodEntry, MoodSummary } from '../types';

export const moodService = {
  createMood(payload: MoodCreatePayload): Promise<MoodEntry> {
    return apiRequest<MoodEntry>('/mood', {
      method: 'POST',
      body: payload,
    });
  },

  listMoods(
    params?: { start_date?: string; end_date?: string; order?: 'asc' | 'desc' },
    signal?: AbortSignal,
  ): Promise<MoodEntry[]> {
    const query = new URLSearchParams();
    if (params?.start_date) query.set('start_date', params.start_date);
    if (params?.end_date) query.set('end_date', params.end_date);
    if (params?.order) query.set('order', params.order);
    const qs = query.toString();
    return apiRequest<MoodEntry[]>(`/mood${qs ? `?${qs}` : ''}`, { signal });
  },

  getMoodSummary(
    params?: { start_date?: string; end_date?: string },
    signal?: AbortSignal,
  ): Promise<MoodSummary> {
    const query = new URLSearchParams();
    if (params?.start_date) query.set('start_date', params.start_date);
    if (params?.end_date) query.set('end_date', params.end_date);
    const qs = query.toString();
    return apiRequest<MoodSummary>(`/mood/summary${qs ? `?${qs}` : ''}`, { signal });
  },
};
