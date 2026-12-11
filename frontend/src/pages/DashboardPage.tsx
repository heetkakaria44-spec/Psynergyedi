import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  ClipboardCheck,
  HeartHandshake,
  MessageSquareHeart,
  Moon,
  Sparkles,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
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
import { useAuth } from '../context/AuthContext';
import { ApiError } from '../services/apiClient';
import { dashboardService } from '../services/dashboardService';
import { interventionService } from '../services/interventionService';
import type { DashboardResponse } from '../types';
import { formatDateTime, formatShortDate } from '../utils/formatters';

export const DashboardPage: React.FC = () => {
  const { user } = useAuth();
  const [dashboard, setDashboard] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [checkinBusy, setCheckinBusy] = useState(false);
  const [checkinMessage, setCheckinMessage] = useState<string | null>(null);

  const loadDashboard = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const data = await dashboardService.getDashboard(signal);
      setDashboard(data);
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      setError(err instanceof ApiError ? err.detail : 'Failed to load wellness dashboard.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    loadDashboard(controller.signal);
    return () => controller.abort();
  }, [loadDashboard]);

  const handleQuickCheckin = async () => {
    setCheckinBusy(true);
    setCheckinMessage(null);
    try {
      await interventionService.createCheckin({ notes: 'Completed daily dashboard check-in' });
      setCheckinMessage('Daily wellness check-in recorded.');
      await loadDashboard();
    } catch (err) {
      setCheckinMessage(
        err instanceof ApiError
          ? err.detail
          : 'Check-in endpoint unavailable. Try recording a mood entry instead.',
      );
    } finally {
      setCheckinBusy(false);
    }
  };

  const displayName =
    dashboard?.user?.preferred_name ||
    dashboard?.user?.name ||
    user?.preferences?.preferred_name ||
    user?.name ||
    'Friend';

  const chartData = (dashboard?.mood_history || []).map((entry) => ({
    date: formatShortDate(entry.created_at),
    mood: entry.score,
    stress: entry.stress_level ?? null,
    sleep: entry.sleep_hours ?? null,
  }));

  return (
    <AppLayout
      title={`Welcome, ${displayName}`}
      subtitle="Your longitudinal wellness overview across mood, screening, and guided support"
      actions={
        <div className="flex items-center gap-2">
          <Link to="/assessments" className="btn-secondary hidden sm:inline-flex">
            <ClipboardCheck className="h-4 w-4 text-teal-600" />
            <span>Take Screening</span>
          </Link>
          <Link to="/chat" className="btn-primary">
            <MessageSquareHeart className="h-4 w-4" />
            <span>Open AI Chat</span>
          </Link>
        </div>
      }
    >
      {loading ? (
        <LoadingState label="Aggregating your wellness overview..." />
      ) : error ? (
        <ErrorBanner message={error} onRetry={() => loadDashboard()} />
      ) : !dashboard ? (
        <EmptyState
          title="No dashboard data available"
          description="Start by logging a mood check-in or writing a journal reflection."
        />
      ) : (
        <div className="space-y-6">
          <DisclaimerNotice compact />

          {/* Top Summary Cards */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="wellness-card">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                <span>Average Mood</span>
                <Activity className="h-4 w-4 text-teal-600" />
              </div>
              <p className="mt-2 text-2xl font-bold text-navy-900">
                {dashboard.mood_summary?.average_mood !== null &&
                dashboard.mood_summary?.average_mood !== undefined
                  ? `${dashboard.mood_summary.average_mood} / 5`
                  : 'No entries yet'}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {dashboard.mood_summary?.total_entries ?? 0} logged check-ins
              </p>
            </div>

            <div className="wellness-card">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                <span>Average Stress</span>
                <Sparkles className="h-4 w-4 text-lavender-600" />
              </div>
              <p className="mt-2 text-2xl font-bold text-navy-900">
                {dashboard.mood_summary?.average_stress !== null &&
                dashboard.mood_summary?.average_stress !== undefined
                  ? `${dashboard.mood_summary.average_stress} / 5`
                  : 'Not recorded'}
              </p>
              <p className="mt-1 text-xs text-slate-500">Computed from valid entries only</p>
            </div>

            <div className="wellness-card">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                <span>Sleep Summary</span>
                <Moon className="h-4 w-4 text-teal-600" />
              </div>
              <p className="mt-2 text-2xl font-bold text-navy-900">
                {dashboard.mood_summary?.average_sleep_hours !== null &&
                dashboard.mood_summary?.average_sleep_hours !== undefined
                  ? `${dashboard.mood_summary.average_sleep_hours} hrs`
                  : 'Not recorded'}
              </p>
              <p className="mt-1 text-xs text-slate-500">Average recorded rest duration</p>
            </div>

            <div className="wellness-card">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                <span>Daily Check-in</span>
                <CheckCircle2
                  className={`h-4 w-4 ${
                    dashboard.checkin_status?.completed_today ? 'text-teal-600' : 'text-slate-400'
                  }`}
                />
              </div>
              <p className="mt-2 text-lg font-bold text-navy-900">
                {dashboard.checkin_status?.completed_today ? 'Completed today' : 'Pending check-in'}
              </p>
              <div className="mt-2 flex items-center gap-2">
                <button
                  type="button"
                  disabled={checkinBusy}
                  onClick={handleQuickCheckin}
                  className="text-xs font-semibold text-teal-600 hover:text-teal-700"
                >
                  {checkinBusy ? 'Recording...' : 'Record quick check-in →'}
                </button>
              </div>
              {checkinMessage && (
                <p className="mt-1 text-[11px] text-slate-500">{checkinMessage}</p>
              )}
            </div>
          </div>

          {/* Mood & Stress Charts */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="wellness-card">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-base font-bold text-navy-900">Mood Trend</h2>
                  <p className="text-xs text-slate-500">Recent emotional check-ins (1–5 scale)</p>
                </div>
                <Link to="/mood" className="text-xs font-semibold text-teal-600 hover:underline">
                  Log mood
                </Link>
              </div>
              {chartData.length === 0 ? (
                <EmptyState
                  title="No mood entries yet"
                  description="Record your first mood check-in to begin visualising longitudinal trends."
                  action={
                    <Link to="/mood" className="btn-primary">
                      Record Mood
                    </Link>
                  }
                />
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={chartData}>
                      <defs>
                        <linearGradient id="moodGradient" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#1F6F78" stopOpacity={0.25} />
                          <stop offset="95%" stopColor="#1F6F78" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#64748B' }} />
                      <YAxis domain={[1, 5]} ticks={[1, 2, 3, 4, 5]} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Area
                        type="monotone"
                        dataKey="mood"
                        name="Mood Score"
                        stroke="#1F6F78"
                        strokeWidth={2.5}
                        fill="url(#moodGradient)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="wellness-card">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-base font-bold text-navy-900">Stress &amp; Sleep Patterns</h2>
                  <p className="text-xs text-slate-500">
                    Stress level (1–5) alongside sleep hours when recorded
                  </p>
                </div>
                <Link
                  to="/analytics"
                  className="text-xs font-semibold text-teal-600 hover:underline"
                >
                  Full analytics
                </Link>
              </div>
              {chartData.every((d) => d.stress === null && d.sleep === null) ? (
                <EmptyState
                  title="No stress or sleep metrics recorded"
                  description="Include optional stress and sleep hours in your mood tracker to inspect trends."
                />
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#64748B' }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Line
                        type="monotone"
                        dataKey="stress"
                        name="Stress (1-5)"
                        stroke="#7B6FA8"
                        strokeWidth={2}
                        connectNulls
                      />
                      <Line
                        type="monotone"
                        dataKey="sleep"
                        name="Sleep (hrs)"
                        stroke="#2B8A93"
                        strokeWidth={2}
                        connectNulls
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          {/* Weekly Insights + Personalised Recommendations */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="wellness-card">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-base font-bold text-navy-900">Weekly Wellness Insights</h2>
                <Link
                  to="/analytics"
                  className="text-xs font-semibold text-teal-600 hover:underline"
                >
                  View insights
                </Link>
              </div>
              {dashboard.weekly_insights.length === 0 ? (
                <EmptyState
                  title="Insufficient data for weekly insights"
                  description="Continue logging moods or check-ins so the Behavioural Analysis Agent can generate grounded weekly observations."
                />
              ) : (
                <div className="space-y-3">
                  {dashboard.weekly_insights.map((insight, index) => (
                    <div
                      key={insight.id || index}
                      className="rounded-xl border border-slate-200/80 bg-canvas p-4"
                    >
                      <span className="inline-block rounded-md bg-lavender-100 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-lavender-600">
                        {insight.insight_type || insight.category || 'Insight'}
                      </span>
                      <h3 className="mt-2 text-sm font-semibold text-navy-900">{insight.title}</h3>
                      <p className="mt-1 text-xs leading-relaxed text-slate-600">
                        {insight.description || insight.summary}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="wellness-card">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-base font-bold text-navy-900">
                  Personalised Recommendations
                </h2>
                <Link
                  to="/interventions"
                  className="text-xs font-semibold text-teal-600 hover:underline"
                >
                  Explore activities
                </Link>
              </div>
              {dashboard.recommendations.length === 0 ? (
                <EmptyState
                  icon={<HeartHandshake className="h-5 w-5" />}
                  title="No personalised recommendations yet"
                  description="Complete a mood check-in, screening, or conversation to receive tailored wellness activities."
                  action={
                    <Link to="/interventions" className="btn-secondary">
                      Browse Interventions
                    </Link>
                  }
                />
              ) : (
                <div className="space-y-3">
                  {dashboard.recommendations.map((rec) => (
                    <div
                      key={rec.id}
                      className="flex items-start justify-between gap-4 rounded-xl border border-slate-200/80 bg-canvas p-4"
                    >
                      <div>
                        <span className="text-[11px] font-semibold uppercase tracking-wide text-teal-700">
                          {rec.category}
                          {rec.duration_minutes ? ` • ${rec.duration_minutes} min` : ''}
                        </span>
                        <h3 className="mt-1 text-sm font-semibold text-navy-900">{rec.title}</h3>
                        <p className="mt-1 text-xs text-slate-600">{rec.description}</p>
                        {rec.reason && (
                          <p className="mt-1.5 text-[11px] text-slate-500">Why: {rec.reason}</p>
                        )}
                      </div>
                      <Link
                        to="/interventions"
                        className="shrink-0 rounded-lg bg-white p-2 text-teal-600 ring-1 ring-slate-200 hover:bg-teal-50"
                        aria-label={`Open ${rec.title}`}
                      >
                        <ArrowRight className="h-4 w-4" />
                      </Link>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Recent Journal Entries + Recent Screenings */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="wellness-card">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-base font-bold text-navy-900">Recent Journal Entries</h2>
                <Link to="/journal" className="text-xs font-semibold text-teal-600 hover:underline">
                  Open journal
                </Link>
              </div>
              {dashboard.recent_journal_entries.length === 0 ? (
                <EmptyState
                  icon={<BookOpen className="h-5 w-5" />}
                  title="Your journal is empty"
                  description="Write private reflections in your digital journal whenever you want to clear your mind."
                  action={
                    <Link to="/journal" className="btn-secondary">
                      Write Entry
                    </Link>
                  }
                />
              ) : (
                <div className="space-y-3">
                  {dashboard.recent_journal_entries.map((entry) => (
                    <Link
                      key={entry.id}
                      to="/journal"
                      className="block rounded-xl border border-slate-200/80 p-3.5 transition-colors hover:border-teal-200 hover:bg-teal-50/20"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="truncate text-sm font-semibold text-navy-900">
                          {entry.title}
                        </h3>
                        <span className="shrink-0 text-[11px] text-slate-400">
                          {formatShortDate(entry.created_at)}
                        </span>
                      </div>
                      {entry.preview && (
                        <p className="mt-1 line-clamp-2 text-xs text-slate-600">{entry.preview}</p>
                      )}
                    </Link>
                  ))}
                </div>
              )}
            </div>

            <div className="wellness-card">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-base font-bold text-navy-900">Recent Screenings</h2>
                <Link
                  to="/assessments"
                  className="text-xs font-semibold text-teal-600 hover:underline"
                >
                  New screening
                </Link>
              </div>
              {dashboard.recent_assessments.length === 0 ? (
                <EmptyState
                  icon={<ClipboardCheck className="h-5 w-5" />}
                  title="No screenings completed"
                  description="PHQ-9 and GAD-7 self-screenings help track emotional wellbeing over time."
                  action={
                    <Link to="/assessments" className="btn-secondary">
                      Start Screening
                    </Link>
                  }
                />
              ) : (
                <div className="space-y-3">
                  {dashboard.recent_assessments.map((item) => (
                    <div
                      key={item.id}
                      className="flex items-center justify-between rounded-xl border border-slate-200/80 p-3.5"
                    >
                      <div>
                        <p className="text-sm font-semibold uppercase text-navy-900">
                          {item.assessment_type}
                        </p>
                        <p className="text-xs text-slate-500">
                          {formatDateTime(item.created_at)}
                        </p>
                      </div>
                      <div className="text-right">
                        <span className="inline-block rounded-full bg-lavender-100 px-2.5 py-0.5 text-xs font-semibold capitalize text-lavender-600">
                          {item.severity} ({item.score})
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </AppLayout>
  );
};
