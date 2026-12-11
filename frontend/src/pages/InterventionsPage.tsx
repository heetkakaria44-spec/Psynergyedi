import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  CheckCircle2,
  Clock,
  HeartHandshake,
  Pause,
  Play,
  Square,
  ThumbsDown,
  ThumbsUp,
  X,
} from 'lucide-react';
import {
  DisclaimerNotice,
  EmptyState,
  ErrorBanner,
  LoadingState,
} from '../components/common/StateViews';
import { AppLayout } from '../components/layout/AppLayout';
import { ApiError } from '../services/apiClient';
import { interventionService } from '../services/interventionService';
import type { Intervention, Recommendation } from '../types';
import { formatDurationSeconds } from '../utils/formatters';

export const InterventionsPage: React.FC = () => {
  const [interventions, setInterventions] = useState<Intervention[]>([]);
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [categoryFilter, setCategoryFilter] = useState<string>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  // Guided Activity Session State
  const [activeExercise, setActiveExercise] = useState<Intervention | null>(null);
  const [timerRunning, setTimerRunning] = useState(false);
  const [remainingSeconds, setRemainingSeconds] = useState(0);
  const intervalRef = useRef<number | null>(null);

  const loadData = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const [intList, recList] = await Promise.all([
        interventionService.listInterventions(signal),
        interventionService.listRecommendations(signal),
      ]);
      setInterventions(intList);
      setRecommendations(recList);
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      setError(
        err instanceof ApiError
          ? err.detail
          : 'Unable to load interventions or recommendations from the backend.',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    loadData(controller.signal);
    return () => controller.abort();
  }, [loadData]);

  useEffect(() => {
    if (!timerRunning) {
      if (intervalRef.current !== null) {
        window.clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
      return;
    }

    intervalRef.current = window.setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev <= 1) {
          setTimerRunning(false);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => {
      if (intervalRef.current !== null) {
        window.clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };
  }, [timerRunning]);

  const startExercise = (item: Intervention) => {
    setActiveExercise(item);
    setRemainingSeconds((item.duration_minutes || 5) * 60);
    setTimerRunning(true);
    setStatusMessage(null);
  };

  const stopAndExitExercise = () => {
    setTimerRunning(false);
    setActiveExercise(null);
    setRemainingSeconds(0);
  };

  const handleCompleteExercise = async (id: string) => {
    try {
      await interventionService.completeIntervention(id);
      setStatusMessage('Intervention completion recorded.');
      stopAndExitExercise();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to record intervention completion.');
    }
  };

  const handleRecommendationFeedback = async (id: string, helpful: boolean) => {
    try {
      await interventionService.submitRecommendationFeedback(id, { helpful });
      setRecommendations((prev) =>
        prev.map((rec) => (rec.id === id ? { ...rec, helpful } : rec)),
      );
      setStatusMessage('Thank you. Your feedback updates future personalisation.');
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to submit recommendation feedback.');
    }
  };

  const categories = ['all', ...Array.from(new Set(interventions.map((i) => i.category)))];
  const filteredInterventions =
    categoryFilter === 'all'
      ? interventions
      : interventions.filter((i) => i.category === categoryFilter);

  return (
    <AppLayout
      title="Wellness Interventions"
      subtitle="Guided breathing, grounding, mindfulness, and personalised activities"
    >
      <div className="space-y-6">
        <DisclaimerNotice compact />

        {statusMessage && (
          <div className="flex items-center gap-2 rounded-xl border border-teal-200 bg-teal-50 px-4 py-3 text-xs font-medium text-teal-800">
            <CheckCircle2 className="h-4 w-4 text-teal-600" />
            <span>{statusMessage}</span>
          </div>
        )}

        {error && <ErrorBanner message={error} onRetry={() => loadData()} />}

        {/* Active Guided Timer Modal/Panel */}
        {activeExercise && (
          <div className="wellness-card border-teal-200 bg-gradient-to-br from-white to-teal-50/40">
            <div className="flex items-start justify-between gap-4">
              <div>
                <span className="text-xs font-semibold uppercase text-teal-700">
                  Guided Activity • {activeExercise.category}
                </span>
                <h2 className="mt-1 text-xl font-bold text-navy-900">{activeExercise.title}</h2>
                <p className="mt-1 text-sm text-slate-600">{activeExercise.description}</p>
              </div>
              <button
                type="button"
                aria-label="Exit guided exercise"
                onClick={stopAndExitExercise}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-navy-900"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-6 grid gap-6 md:grid-cols-2">
              <div className="flex flex-col items-center justify-center rounded-2xl border border-teal-100 bg-white p-6">
                <div
                  className={`flex h-32 w-32 items-center justify-center rounded-full bg-teal-50 text-2xl font-bold text-teal-700 ring-4 ring-teal-100 ${
                    timerRunning && activeExercise.category === 'breathing' ? 'animate-breathe' : ''
                  }`}
                >
                  {formatDurationSeconds(remainingSeconds)}
                </div>
                <p className="mt-3 text-xs text-slate-500">
                  {timerRunning
                    ? activeExercise.category === 'breathing'
                      ? 'Inhale steadily... exhale slowly...'
                      : 'Take this moment at a comfortable pace'
                    : 'Timer paused'}
                </p>

                <div className="mt-4 flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setTimerRunning((prev) => !prev)}
                    className="btn-secondary"
                  >
                    {timerRunning ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
                    <span>{timerRunning ? 'Pause' : 'Resume'}</span>
                  </button>
                  <button
                    type="button"
                    onClick={stopAndExitExercise}
                    className="btn-secondary text-rose-700"
                  >
                    <Square className="h-4 w-4" />
                    <span>Stop</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleCompleteExercise(activeExercise.id)}
                    className="btn-primary"
                  >
                    <CheckCircle2 className="h-4 w-4" />
                    <span>Mark Complete</span>
                  </button>
                </div>
              </div>

              <div className="rounded-2xl border border-slate-200/80 bg-white p-5">
                <h3 className="text-sm font-bold text-navy-900">Guided Steps</h3>
                {activeExercise.steps && activeExercise.steps.length > 0 ? (
                  <ol className="mt-3 space-y-2 text-xs leading-relaxed text-slate-700">
                    {activeExercise.steps.map((stepText, idx) => (
                      <li key={idx} className="flex gap-2">
                        <span className="font-bold text-teal-700">{idx + 1}.</span>
                        <span>{stepText}</span>
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="mt-3 text-xs leading-relaxed text-slate-600">
                    {activeExercise.description}
                  </p>
                )}
              </div>
            </div>
          </div>
        )}

        {loading ? (
          <LoadingState label="Loading wellness interventions..." />
        ) : (
          <>
            {/* Personalised Recommendations */}
            <section className="wellness-card">
              <h2 className="mb-4 text-base font-bold text-navy-900">
                Personalised Recommendations
              </h2>
              {recommendations.length === 0 ? (
                <EmptyState
                  title="No personalised recommendations yet"
                  description="Recommendations adapt as you track mood, complete screenings, or chat with PSYNERGY AI."
                />
              ) : (
                <div className="grid gap-4 md:grid-cols-2">
                  {recommendations.map((rec) => (
                    <div
                      key={rec.id}
                      className="flex flex-col justify-between rounded-2xl border border-slate-200/80 bg-canvas p-4"
                    >
                      <div>
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-semibold uppercase text-teal-700">
                            {rec.category}
                          </span>
                          <span className="inline-flex items-center gap-1 text-slate-500">
                            <Clock className="h-3.5 w-3.5" />
                            {rec.duration_minutes ? `${rec.duration_minutes} min` : 'Self-paced'}
                          </span>
                        </div>
                        <h3 className="mt-2 text-sm font-bold text-navy-900">{rec.title}</h3>
                        <p className="mt-1 text-xs text-slate-600">{rec.description}</p>
                        {rec.reason && (
                          <p className="mt-1.5 text-[11px] text-lavender-600">
                            Reason: {rec.reason}
                          </p>
                        )}
                      </div>

                      <div className="mt-4 flex items-center justify-between border-t border-slate-200/70 pt-3 text-xs">
                        <span className="text-slate-500">Was this helpful?</span>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => handleRecommendationFeedback(rec.id, true)}
                            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 font-medium ${
                              rec.helpful === true
                                ? 'bg-teal-600 text-white'
                                : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-teal-50'
                            }`}
                          >
                            <ThumbsUp className="h-3.5 w-3.5" />
                            <span>Helpful</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => handleRecommendationFeedback(rec.id, false)}
                            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 font-medium ${
                              rec.helpful === false
                                ? 'bg-navy-900 text-white'
                                : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-100'
                            }`}
                          >
                            <ThumbsDown className="h-3.5 w-3.5" />
                            <span>Not now</span>
                          </button>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Intervention Library */}
            <section className="wellness-card">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-bold text-navy-900">Guided Exercise Library</h2>
                  <p className="text-xs text-slate-500">
                    General self-guided wellness exercises, not medical treatment.
                  </p>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {categories.map((cat) => (
                    <button
                      key={cat}
                      type="button"
                      onClick={() => setCategoryFilter(cat)}
                      className={`rounded-lg px-3 py-1.5 text-xs font-semibold capitalize transition-colors ${
                        categoryFilter === cat
                          ? 'bg-navy-900 text-white'
                          : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                      }`}
                    >
                      {cat.replace('_', ' ')}
                    </button>
                  ))}
                </div>
              </div>

              {filteredInterventions.length === 0 ? (
                <EmptyState
                  icon={<HeartHandshake className="h-5 w-5" />}
                  title="No interventions available"
                  description="Guided exercises will appear once the Therapy & Intervention service is connected."
                />
              ) : (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {filteredInterventions.map((item) => (
                    <div
                      key={item.id}
                      className="flex flex-col justify-between rounded-2xl border border-slate-200/80 p-5"
                    >
                      <div>
                        <div className="flex items-center justify-between text-xs">
                          <span className="rounded-md bg-lavender-100 px-2 py-0.5 font-semibold capitalize text-lavender-600">
                            {item.category}
                          </span>
                          <span className="text-slate-400">{item.duration_minutes} min</span>
                        </div>
                        <h3 className="mt-3 text-base font-bold text-navy-900">{item.title}</h3>
                        <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
                          {item.description}
                        </p>
                      </div>

                      <div className="mt-5 flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => startExercise(item)}
                          className="btn-primary flex-1 text-xs"
                        >
                          <Play className="h-3.5 w-3.5" />
                          <span>Start Exercise</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleCompleteExercise(item.id)}
                          className="btn-secondary text-xs"
                        >
                          Complete
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </AppLayout>
  );
};
