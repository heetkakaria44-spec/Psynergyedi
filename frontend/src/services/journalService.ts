import { apiRequest } from './apiClient';
import type { JournalCreatePayload, JournalEntry, JournalUpdatePayload } from '../types';

export const journalService = {
  createEntry(payload: JournalCreatePayload): Promise<JournalEntry> {
    return apiRequest<JournalEntry>('/journal', {
      method: 'POST',
      body: payload,
    });
  },

  listEntries(
    params?: { search?: string; emotion?: string; start_date?: string; end_date?: string },
    signal?: AbortSignal,
  ): Promise<JournalEntry[]> {
    const query = new URLSearchParams();
    if (params?.search) query.set('search', params.search);
    if (params?.emotion) query.set('emotion', params.emotion);
    if (params?.start_date) query.set('start_date', params.start_date);
    if (params?.end_date) query.set('end_date', params.end_date);
    const qs = query.toString();
    return apiRequest<JournalEntry[]>(`/journal${qs ? `?${qs}` : ''}`, { signal });
  },

  getEntry(entryId: string, signal?: AbortSignal): Promise<JournalEntry> {
    return apiRequest<JournalEntry>(`/journal/${entryId}`, { signal });
  },

  updateEntry(entryId: string, payload: JournalUpdatePayload): Promise<JournalEntry> {
    return apiRequest<JournalEntry>(`/journal/${entryId}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  deleteEntry(entryId: string): Promise<void> {
    return apiRequest<void>(`/journal/${entryId}`, { method: 'DELETE' });
  },
};
