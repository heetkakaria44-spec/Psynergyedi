import React, { useCallback, useEffect, useState } from 'react';
import { BarChart3, Info } from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  DisclaimerNotice,
  EmptyState,
  ErrorBanner,
  LoadingState,
} from '../components/common/StateViews';
import { AppLayout } from '../components/layout/AppLayout';
import { analyticsService } from '../services/analyticsService';
import { ApiError } from '../services/apiClient';
import type {
  BehaviourAnalyticsResponse,
  MoodAnalyticsResponse,
  WeeklySummaryResponse,
} from '../types';
import { formatShortDate } from '../utils/formatters';

const DONUT_COLORS = ['#1F6F78', '#2B8A93', '#7B6FA8', '#0F223A', '#64748B', '#94A3B8'];

export const AnalyticsPage: React.FC = () => {
  const [moodData, setMoodData] = useState<MoodAnalyticsResponse | null>(null);
  const [behaviourData, setBehaviourData] = useState<BehaviourAnalyticsResponse | null>(null);
  const [weeklyData, setWeeklyData] = useState<WeeklySummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const [mood, behaviour, weekly] = await Promise.all([
        analyticsService.getMoodAnalytics(signal),
        analyticsService.getBehaviourAnalytics(signal),
        analyticsService.getWeeklySummary(signal),
      ]);
      setMoodData(mood);
      setBehaviourData(behaviour);
      setWeeklyData(weekly);
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      setError(
        err instanceof ApiError
          ? err.detail
          : 'Unable to load behavioural analytics from the intelligence backend.',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    loadAnalytics(controller.signal);
    return () => controller.abort();
  }, [loadAnalytics]);

  const trendSeries = (moodData?.trends || []).map((item) => ({
    date: formatShortDate(item.date),
    mood: item.score ?? null,
    stress: item.stress_level ?? null,
    sleep: item.sleep_hours ?? null,
  }));

  const emotionEntries = Object.entries(moodData?.emotion_distribution || {}).map(
    ([name, value]) => ({ name, value }),
  );

  const weeklyComparison =
    weeklyData?.current_week || weeklyData?.previous_week
      ? [
          {
            metric: 'Mood',
            current: weeklyData?.current_week?.average_mood ?? 0,
            previous: weeklyData?.previous_week?.average_mood ?? 0,
          },
          {
            metric: 'Stress',
            current: weeklyData?.current_week?.average_stress ?? 0,
            previous: weeklyData?.previous_week?.average_stress ?? 0,
          },
          {
            metric: 'Sleep (hrs)',
            current: weeklyData?.current_week?.average_sleep_hours ?? 0,
            previous: weeklyData?.previous_week?.average_sleep_hours ?? 0,
          },
        ]
      : [];

  const assessmentSeries = (behaviourData?.assessment_history || []).map((item) => ({
    label: `${item.assessment_type.toUpperCase()} (${formatShortDate(item.timestamp || item.created_at)})`,
    score: item.score,
  }));

  return (
    <AppLayout
      title="Behavioural Analytics"
      subtitle="Insights generated directly by the Behavioural Analysis Agent"
    >
      <div className="space-y-6">
        <DisclaimerNotice compact />

        {loading ? (
          <LoadingState label="Fetching behavioural analytics..." />
        ) : error ? (
          <ErrorBanner message={error} onRetry={() => loadAnalytics()} />
        ) : (
          <>
            {/* Weekly Summary */}
            <div className="wellness-card">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-base font-bold text-navy-900">Weekly Wellness Summary</h2>
                {behaviourData?.intervention_completion_count !== undefined && (
                  <span className="rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
                    {behaviourData.intervention_completion_count} completed interventions
                  </span>
                )}
              </div>

              {weeklyData?.insufficient_data ? (
                <div className="mt-3 flex items-start gap-2.5 rounded-xl bg-slate-50 p-4 text-xs text-slate-600">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-teal-600" />
                  <p>
                    {weeklyData.message ||
                      'Insufficient historical data to produce a reliable weekly comparison yet.'}
                  </p>
                </div>
              ) : (
                <div className="mt-3 space-y-3">
                  {weeklyData?.summary && (
                    <p className="text-sm leading-relaxed text-slate-700">{weeklyData.summary}</p>
                  )}
                  {weeklyComparison.length > 0 && (
                    <div className="h-56 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={weeklyComparison}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                          <XAxis dataKey="metric" tick={{ fontSize: 12 }} />
                          <YAxis tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="previous" name="Previous Week" fill="#94A3B8" radius={[6, 6, 0, 0]} />
                          <Bar dataKey="current" name="Current Week" fill="#1F6F78" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Mood, Stress, Sleep, Emotion Charts */}
            {moodData?.insufficient_data || trendSeries.length === 0 ? (
              <EmptyState
                icon={<BarChart3 className="h-5 w-5" />}
                title="Insufficient mood analytics data"
                description={
                  moodData?.message ||
                  'Record additional mood entries so longitudinal trends can be visualised accurately without fabricating patterns.'
                }
              />
            ) : (
              <div className="grid gap-6 lg:grid-cols-2">
                <div className="wellness-card">
                  <h3 className="mb-3 text-sm font-bold text-navy-900">Mood Over Time</h3>
                  <div className="h-60 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={trendSeries}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                        <YAxis domain={[1, 5]} ticks={[1, 2, 3, 4, 5]} tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Area
                          type="monotone"
                          dataKey="mood"
                          name="Mood"
                          stroke="#1F6F78"
                          fill="#D6EEF0"
                          strokeWidth={2}
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="wellness-card">
                  <h3 className="mb-3 text-sm font-bold text-navy-900">Emotion Distribution</h3>
                  {emotionEntries.length === 0 ? (
                    <EmptyState
                      title="No emotion distribution recorded"
                      description="Emotion labels appear once mood check-ins are logged."
                    />
                  ) : (
                    <div className="h-60 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie
                            data={emotionEntries}
                            dataKey="value"
                            nameKey="name"
                            innerRadius={48}
                            outerRadius={80}
                            paddingAngle={3}
                          >
                            {emotionEntries.map((item, idx) => (
                              <Cell key={item.name} fill={DONUT_COLORS[idx % DONUT_COLORS.length]} />
                            ))}
                          </Pie>
                          <Tooltip />
                        </PieChart>
                      </ResponsiveContainer>
                    </div>
                  )}
                </div>

                <div className="wellness-card">
                  <h3 className="mb-3 text-sm font-bold text-navy-900">Stress &amp; Sleep Trends</h3>
                  <div className="h-60 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={trendSeries}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                        <YAxis tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Line
                          type="monotone"
                          dataKey="stress"
                          name="Stress"
                          stroke="#7B6FA8"
                          strokeWidth={2}
                          connectNulls
                        />
                        <Line
                          type="monotone"
                          dataKey="sleep"
                          name="Sleep hrs"
                          stroke="#2B8A93"
                          strokeWidth={2}
                          connectNulls
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="wellness-card">
                  <h3 className="mb-3 text-sm font-bold text-navy-900">Assessment Score History</h3>
                  {assessmentSeries.length === 0 ? (
                    <EmptyState
                      title="No screening scores yet"
                      description="Completed PHQ-9 and GAD-7 scores will display here."
                    />
                  ) : (
                    <div className="h-60 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={assessmentSeries}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                          <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                          <YAxis tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="score" name="Score" fill="#7B6FA8" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Behavioural Insights & Data Limitations */}
            <div className="grid gap-6 lg:grid-cols-2">
              <div className="wellness-card">
                <h2 className="mb-3 text-base font-bold text-navy-900">Behavioural Insights</h2>
                {!behaviourData?.insights || behaviourData.insights.length === 0 ? (
                  <EmptyState
                    title="Insufficient behavioural insights"
                    description={
                      behaviourData?.message ||
                      'More observations across mood, sleep, or screenings are needed before behavioural patterns can be reported.'
                    }
                  />
                ) : (
                  <div className="space-y-3">
                    {behaviourData.insights.map((insight, idx) => (
                      <div key={insight.id || idx} className="rounded-xl bg-canvas p-4">
                        <span className="text-[11px] font-semibold uppercase text-teal-700">
                          {insight.insight_type || insight.category || 'Pattern'}
                        </span>
                        <h3 className="mt-1 text-sm font-semibold text-navy-900">{insight.title}</h3>
                        <p className="mt-1 text-xs leading-relaxed text-slate-600">
                          {insight.description || insight.summary}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="wellness-card">
                <h2 className="mb-3 text-base font-bold text-navy-900">
                  Data Scope &amp; Limitations
                </h2>
                <ul className="space-y-2 text-xs leading-relaxed text-slate-600">
                  <li>
                    • Analytics reflect only records submitted by your account and respect your
                    journal analysis consent setting.
                  </li>
                  <li>
                    • Missing sleep or stress entries are excluded from averages rather than treated
                    as zero.
                  </li>
                  <li>
                    • Observed patterns are descriptive wellness summaries and not clinical
                    diagnoses.
                  </li>
                  {behaviourData?.data_limitations?.map((item, idx) => (
                    <li key={idx}>• {item}</li>
                  ))}
                </ul>
              </div>
            </div>
          </>
        )}
      </div>
    </AppLayout>
  );
};
