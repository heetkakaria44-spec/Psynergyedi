import { apiRequest } from './apiClient';
import type { DashboardResponse } from '../types';

export const dashboardService = {
  getDashboard(signal?: AbortSignal): Promise<DashboardResponse> {
    return apiRequest<DashboardResponse>('/dashboard', { signal });
  },
};
