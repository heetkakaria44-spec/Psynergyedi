import { apiRequest } from './apiClient';
import type { AssessmentDefinition, AssessmentResult } from '../types';

interface AssessmentDefinitionWire extends AssessmentDefinition {
  answer_options?: Array<{ value: number; label: string }>;
}

function normaliseDefinition(raw: AssessmentDefinitionWire): AssessmentDefinition {
  return {
    ...raw,
    options: raw.options || raw.answer_options,
  };
}

export const assessmentService = {
  async listAssessments(signal?: AbortSignal): Promise<AssessmentDefinition[]> {
    const data = await apiRequest<
      AssessmentDefinitionWire[] | { assessments?: AssessmentDefinitionWire[] }
    >('/assessments', { signal });
    const list = Array.isArray(data) ? data : Array.isArray(data?.assessments) ? data.assessments : [];
    return list.map(normaliseDefinition);
  },

  async getAssessment(assessmentType: string, signal?: AbortSignal): Promise<AssessmentDefinition> {
    const data = await apiRequest<AssessmentDefinitionWire>(`/assessments/${assessmentType}`, {
      signal,
    });
    return normaliseDefinition(data);
  },

  submitAssessment(assessmentType: string, answers: number[]): Promise<AssessmentResult> {
    return apiRequest<AssessmentResult>(`/assessments/${assessmentType}/submit`, {
      method: 'POST',
      body: { answers },
    });
  },

  async getHistory(signal?: AbortSignal): Promise<AssessmentResult[]> {
    const data = await apiRequest<AssessmentResult[] | { history?: AssessmentResult[] }>(
      '/assessments/history',
      { signal },
    );
    if (Array.isArray(data)) {
      return data;
    }
    return Array.isArray(data?.history) ? data.history : [];
  },
};
