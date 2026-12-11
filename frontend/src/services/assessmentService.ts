import { apiRequest } from './apiClient';
import type { AssessmentDefinition, AssessmentResult } from '../types';

export const assessmentService = {
  listAssessments(signal?: AbortSignal): Promise<AssessmentDefinition[]> {
    return apiRequest<AssessmentDefinition[]>('/assessments', { signal });
  },

  getAssessment(assessmentType: string, signal?: AbortSignal): Promise<AssessmentDefinition> {
    return apiRequest<AssessmentDefinition>(`/assessments/${assessmentType}`, { signal });
  },

  submitAssessment(assessmentType: string, answers: number[]): Promise<AssessmentResult> {
    return apiRequest<AssessmentResult>(`/assessments/${assessmentType}/submit`, {
      method: 'POST',
      body: { answers },
    });
  },

  getHistory(signal?: AbortSignal): Promise<AssessmentResult[]> {
    return apiRequest<AssessmentResult[]>('/assessments/history', { signal });
  },
};
