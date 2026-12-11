import React, { useCallback, useEffect, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  Loader2,
  ShieldAlert,
} from 'lucide-react';
import {
  DisclaimerNotice,
  EmptyState,
  ErrorBanner,
  LoadingState,
} from '../components/common/StateViews';
import { AppLayout } from '../components/layout/AppLayout';
import { ApiError } from '../services/apiClient';
import { assessmentService } from '../services/assessmentService';
import type { AssessmentDefinition, AssessmentResult } from '../types';
import { formatDateTime } from '../utils/formatters';

const DEFAULT_CHOICES = [
  { value: 0, label: 'Not at all' },
  { value: 1, label: 'Several days' },
  { value: 2, label: 'More than half the days' },
  { value: 3, label: 'Nearly every day' },
];

export const AssessmentsPage: React.FC = () => {
  const [available, setAvailable] = useState<AssessmentDefinition[]>([]);
  const [history, setHistory] = useState<AssessmentResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [activeDef, setActiveDef] = useState<AssessmentDefinition | null>(null);
  const [answers, setAnswers] = useState<Array<number | null>>([]);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [latestResult, setLatestResult] = useState<AssessmentResult | null>(null);

  const loadOverview = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const [defs, hist] = await Promise.all([
        assessmentService.listAssessments(signal),
        assessmentService.getHistory(signal),
      ]);
      setAvailable(defs);
      setHistory(hist);
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      setError(
        err instanceof ApiError
          ? err.detail
          : 'Screening service unavailable. Ensure the assessments API is running.',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    loadOverview(controller.signal);
    return () => controller.abort();
  }, [loadOverview]);

  const handleStartAssessment = async (assessmentType: string) => {
    setError(null);
    setLatestResult(null);
    try {
      const detail = await assessmentService.getAssessment(assessmentType);
      setActiveDef(detail);
      setAnswers(new Array(detail.questions.length).fill(null));
      setCurrentIdx(0);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to load questionnaire questions.');
    }
  };

  const handleSelectChoice = (value: number) => {
    setAnswers((prev) => {
      const next = [...prev];
      next[currentIdx] = value;
      return next;
    });
  };

  const handleSubmit = async () => {
    if (!activeDef) return;
    if (answers.some((val) => val === null)) {
      setError('Please answer every question before submitting the screening.');
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      const result = await assessmentService.submitAssessment(
        activeDef.assessment_type,
        answers as number[],
      );
      setLatestResult(result);
      setActiveDef(null);
      await loadOverview();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to submit screening answers.');
    } finally {
      setSubmitting(false);
    }
  };

  const renderActiveQuestionnaire = () => {
    if (!activeDef) return null;
    const total = activeDef.questions.length;
    const currentRaw = activeDef.questions[currentIdx];
    const questionText = typeof currentRaw === 'string' ? currentRaw : currentRaw?.text || '';
    const choices =
      (typeof currentRaw !== 'string' && currentRaw?.options) ||
      activeDef.options ||
      DEFAULT_CHOICES;
    const selectedChoice = answers[currentIdx];
    const answeredCount = answers.filter((v) => v !== null).length;

    return (
      <div className="wellness-card space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
          <div>
            <span className="text-xs font-semibold uppercase tracking-wide text-teal-700">
              {activeDef.assessment_type}
            </span>
            <h2 className="mt-1 text-lg font-bold text-navy-900">{activeDef.title}</h2>
            <p className="mt-1 text-xs text-slate-500">
              {activeDef.reporting_period ||
                'Over the last 2 weeks, how often have you been bothered by the following?'}
            </p>
          </div>
          <button
            type="button"
            onClick={() => setActiveDef(null)}
            className="text-xs font-semibold text-slate-500 hover:text-navy-900"
          >
            Exit questionnaire
          </button>
        </div>

        {/* Progress */}
        <div>
          <div className="mb-1.5 flex items-center justify-between text-xs text-slate-500">
            <span>
              Question {currentIdx + 1} of {total}
            </span>
            <span>
              {answeredCount} / {total} answered
            </span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
            <div
              className="h-full bg-teal-600 transition-all"
              style={{ width: `${((currentIdx + 1) / Math.max(total, 1)) * 100}%` }}
            />
          </div>
        </div>

        <div>
          <p className="text-base font-semibold text-navy-900">{questionText}</p>
          <div className="mt-4 grid gap-2.5">
            {choices.map((choice) => {
              const active = selectedChoice === choice.value;
              return (
                <button
                  key={choice.value}
                  type="button"
                  onClick={() => handleSelectChoice(choice.value)}
                  className={`flex items-center justify-between rounded-xl border px-4 py-3 text-left text-sm font-medium transition-colors ${
                    active
                      ? 'border-teal-600 bg-teal-50 text-teal-800'
                      : 'border-slate-200 bg-white text-navy-800 hover:bg-slate-50'
                  }`}
                >
                  <span>{choice.label}</span>
                  <span className="text-xs text-slate-400">({choice.value})</span>
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex items-center justify-between border-t border-slate-100 pt-4">
          <button
            type="button"
            disabled={currentIdx === 0}
            onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
            className="btn-secondary"
          >
            <ArrowLeft className="h-4 w-4" />
            <span>Previous</span>
          </button>

          {currentIdx < total - 1 ? (
            <button
              type="button"
              disabled={selectedChoice === null}
              onClick={() => setCurrentIdx((i) => Math.min(total - 1, i + 1))}
              className="btn-primary"
            >
              <span>Next</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          ) : (
            <button
              type="button"
              disabled={submitting || answers.some((v) => v === null)}
              onClick={handleSubmit}
              className="btn-primary"
            >
              {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>{submitting ? 'Scoring...' : 'Submit Screening'}</span>
            </button>
          )}
        </div>
      </div>
    );
  };

  return (
    <AppLayout
      title="Psychological Screening"
      subtitle="Structured PHQ-9 and GAD-7 self-reflection questionnaires"
    >
      <div className="space-y-6">
        <DisclaimerNotice />

        {error && <ErrorBanner message={error} onRetry={() => loadOverview()} />}

        {latestResult && (
          <div className="wellness-card border-teal-200 bg-teal-50/30">
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-5 w-5 text-teal-600" />
                  <h2 className="text-base font-bold uppercase text-navy-900">
                    {latestResult.assessment_type} Screening Summary
                  </h2>
                </div>
                <p className="mt-2 text-2xl font-bold text-navy-900">
                  Score: {latestResult.score}{' '}
                  <span className="ml-2 rounded-full bg-lavender-100 px-3 py-0.5 text-xs font-semibold capitalize text-lavender-600">
                    {latestResult.severity}
                  </span>
                </p>
                <p className="mt-2 text-sm leading-relaxed text-slate-700">
                  {latestResult.interpretation}
                </p>
                <p className="mt-2 text-xs text-slate-500">
                  Note: Screening scores are informational wellness indicators and do not establish
                  a clinical diagnosis.
                </p>
              </div>
            </div>

            {latestResult.requires_support && (
              <div className="mt-4 rounded-xl border border-lavender-200 bg-lavender-50 p-4 text-xs text-navy-900">
                <div className="flex items-start gap-2.5">
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-lavender-600" />
                  <div>
                    <p className="font-semibold">Additional Human Support Recommended</p>
                    <p className="mt-1 text-slate-700">
                      Based on your responses, connecting with a qualified mental health
                      professional or trusted support contact is strongly encouraged.
                    </p>
                    {latestResult.safety_resources && latestResult.safety_resources.length > 0 && (
                      <ul className="mt-2 space-y-1">
                        {latestResult.safety_resources.map((res, idx) => (
                          <li key={idx}>
                            <span className="font-semibold">{res.name || res.title}</span>
                            {res.contact ? ` — ${res.contact}` : ''}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              </div>
            )}

            {latestResult.recommendations && latestResult.recommendations.length > 0 && (
              <div className="mt-4 border-t border-slate-200/70 pt-4">
                <p className="text-xs font-semibold text-navy-800">Suggested Next Steps</p>
                <div className="mt-2 grid gap-2 sm:grid-cols-2">
                  {latestResult.recommendations.map((rec) => (
                    <div key={rec.id} className="rounded-xl bg-white p-3 text-xs ring-1 ring-slate-200">
                      <p className="font-semibold text-navy-900">{rec.title}</p>
                      <p className="mt-0.5 text-slate-600">{rec.description}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {activeDef ? (
          renderActiveQuestionnaire()
        ) : loading ? (
          <LoadingState label="Loading questionnaires..." />
        ) : (
          <>
            {/* Selection Cards */}
            {available.length === 0 ? (
              <EmptyState
                icon={<ClipboardCheck className="h-5 w-5" />}
                title="No assessments available"
                description="Assessment definitions could not be retrieved from the intelligence backend."
              />
            ) : (
              <div className="grid gap-6 md:grid-cols-2">
                {available.map((item) => (
                  <div key={item.assessment_type} className="wellness-card flex flex-col justify-between">
                    <div>
                      <span className="inline-block rounded-lg bg-teal-50 px-2.5 py-1 text-xs font-bold uppercase text-teal-700">
                        {item.assessment_type}
                      </span>
                      <h2 className="mt-3 text-lg font-bold text-navy-900">{item.title}</h2>
                      <p className="mt-1.5 text-sm text-slate-600">
                        {item.description ||
                          'Standardised self-report reflection questionnaire scored on a 0–3 frequency scale.'}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleStartAssessment(item.assessment_type)}
                      className="btn-primary mt-5 w-fit"
                    >
                      <span>Start {item.assessment_type.toUpperCase()}</span>
                      <ArrowRight className="h-4 w-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}

            {/* Assessment History */}
            <div className="wellness-card">
              <h2 className="mb-4 text-base font-bold text-navy-900">Screening History</h2>
              {history.length === 0 ? (
                <EmptyState
                  title="No completed screenings yet"
                  description="Completed PHQ-9 and GAD-7 results will appear here so you can observe changes over time."
                />
              ) : (
                <div className="space-y-3">
                  {history.map((item, idx) => (
                    <div
                      key={item.id || idx}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200/80 p-4"
                    >
                      <div>
                        <p className="text-sm font-bold uppercase text-navy-900">
                          {item.assessment_type}
                        </p>
                        <p className="mt-0.5 text-xs text-slate-500">
                          {formatDateTime(item.timestamp || item.created_at)}
                        </p>
                        {item.interpretation && (
                          <p className="mt-1 text-xs text-slate-600">{item.interpretation}</p>
                        )}
                      </div>
                      <span className="rounded-full bg-lavender-100 px-3 py-1 text-xs font-semibold capitalize text-lavender-600">
                        Score {item.score} • {item.severity}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </AppLayout>
  );
};
