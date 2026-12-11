import React, { useCallback, useEffect, useState } from 'react';
import { Loader2, PlusCircle } from 'lucide-react';
import {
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
import { EmptyState, ErrorBanner, LoadingState } from '../components/common/StateViews';
import { AppLayout } from '../components/layout/AppLayout';
import { ApiError } from '../services/apiClient';
import { moodService } from '../services/moodService';
import type { MoodEntry, MoodSummary } from '../types';
import { formatDateTime, formatShortDate } from '../utils/formatters';

const MOOD_LEVELS = [
  { score: 1, label: 'Very Low' },
  { score: 2, label: 'Low' },
  { score: 3, label: 'Neutral' },
  { score: 4, label: 'Good' },
  { score: 5, label: 'Very Good' },
];

const EMOTION_OPTIONS = [
  'calm',
  'hopeful',
  'grateful',
  'neutral',
  'tired',
  'stressed',
  'anxious',
  'overwhelmed',
  'sad',
];

const PIE_COLORS = ['#1F6F78', '#2B8A93', '#7B6FA8', '#0F223A', '#64748B', '#94A3B8'];

export const MoodPage: React.FC = () => {
  const [entries, setEntries] = useState<MoodEntry[]>([]);
  const [summary, setSummary] = useState<MoodSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  // Form
  const [score, setScore] = useState<number>(3);
  const [emotion, setEmotion] = useState<string>('calm');
  const [stressLevel, setStressLevel] = useState<string>('3');
  const [sleepHours, setSleepHours] = useState<string>('7');
  const [notes, setNotes] = useState<string>('');
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadMoodData = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      const params = {
        start_date: startDate || undefined,
        end_date: endDate || undefined,
      };
      try {
        const [history, sum] = await Promise.all([
          moodService.listMoods({ ...params, order: 'desc' }, signal),
          moodService.getMoodSummary(params, signal),
        ]);
        setEntries(history);
        setSummary(sum);
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setError(err instanceof ApiError ? err.detail : 'Failed to load mood history.');
      } finally {
        setLoading(false);
      }
    },
    [startDate, endDate],
  );

  useEffect(() => {
    const controller = new AbortController();
    loadMoodData(controller.signal);
    return () => controller.abort();
  }, [loadMoodData]);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setFormError(null);

    if (score < 1 || score > 5) {
      setFormError('Mood score must be between 1 and 5.');
      return;
    }
    const parsedStress = stressLevel ? Number(stressLevel) : null;
    if (parsedStress !== null && (Number.isNaN(parsedStress) || parsedStress < 1 || parsedStress > 5)) {
      setFormError('Stress level must be between 1 and 5.');
      return;
    }
    const parsedSleep = sleepHours !== '' ? Number(sleepHours) : null;
    if (parsedSleep !== null && (Number.isNaN(parsedSleep) || parsedSleep < 0 || parsedSleep > 24)) {
      setFormError('Sleep hours must be between 0 and 24.');
      return;
    }

    setSubmitting(true);
    try {
      await moodService.createMood({
        score,
        emotion,
        stress_level: parsedStress,
        sleep_hours: parsedSleep,
        notes: notes.trim() || undefined,
      });
      setNotes('');
      await loadMoodData();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.detail : 'Unable to save mood check-in.');
    } finally {
      setSubmitting(false);
    }
  };

  const chronologicalData = [...entries]
    .reverse()
    .map((item) => ({
      date: formatShortDate(item.created_at),
      mood: item.score,
      stress: item.stress_level ?? null,
      sleep: item.sleep_hours ?? null,
    }));

  const emotionDistribution = Object.entries(summary?.emotion_counts || {}).map(([name, value]) => ({
    name,
    value,
  }));

  return (
    <AppLayout
      title="Mood Tracker"
      subtitle="Log daily emotional check-ins, stress levels, and sleep duration"
    >
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Submission Form */}
        <section className="wellness-card lg:col-span-5">
          <h2 className="text-base font-bold text-navy-900">Record Mood Check-In</h2>
          <p className="mt-1 text-xs text-slate-500">
            Stored securely in your personal wellness record.
          </p>

          {formError && (
            <div className="mt-4">
              <ErrorBanner message={formError} />
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div>
              <span className="block text-xs font-semibold text-navy-800">
                Mood score (1 to 5)
              </span>
              <div className="mt-2 grid grid-cols-5 gap-2">
                {MOOD_LEVELS.map((level) => (
                  <button
                    key={level.score}
                    type="button"
                    onClick={() => setScore(level.score)}
                    className={`rounded-xl border px-2 py-2.5 text-center transition-colors ${
                      score === level.score
                        ? 'border-teal-600 bg-teal-50 text-teal-800'
                        : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    <span className="block text-sm font-bold">{level.score}</span>
                    <span className="block text-[10px]">{level.label}</span>
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label htmlFor="mood-emotion" className="block text-xs font-semibold text-navy-800">
                Primary emotion
              </label>
              <select
                id="mood-emotion"
                value={emotion}
                onChange={(e) => setEmotion(e.target.value)}
                className="input-field mt-1.5 capitalize"
              >
                {EMOTION_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="stress-level"
                  className="block text-xs font-semibold text-navy-800"
                >
                  Stress level (1–5, optional)
                </label>
                <select
                  id="stress-level"
                  value={stressLevel}
                  onChange={(e) => setStressLevel(e.target.value)}
                  className="input-field mt-1.5"
                >
                  <option value="">Not specified</option>
                  {[1, 2, 3, 4, 5].map((n) => (
                    <option key={n} value={String(n)}>
                      {n} — {n === 1 ? 'Minimal' : n === 5 ? 'Very high' : 'Moderate'}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="sleep-hours"
                  className="block text-xs font-semibold text-navy-800"
                >
                  Sleep hours (0–24, optional)
                </label>
                <input
                  id="sleep-hours"
                  type="number"
                  min={0}
                  max={24}
                  step={0.5}
                  value={sleepHours}
                  onChange={(e) => setSleepHours(e.target.value)}
                  className="input-field mt-1.5"
                />
              </div>
            </div>

            <div>
              <label htmlFor="mood-notes" className="block text-xs font-semibold text-navy-800">
                Context notes (optional)
              </label>
              <textarea
                id="mood-notes"
                rows={3}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="What influenced how you feel today?"
                className="input-field mt-1.5"
              />
            </div>

            <button type="submit" disabled={submitting} className="btn-primary w-full">
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <PlusCircle className="h-4 w-4" />
              )}
              <span>{submitting ? 'Saving check-in...' : 'Save Mood Check-In'}</span>
            </button>
          </form>
        </section>

        {/* Summary + Charts */}
        <section className="space-y-6 lg:col-span-7">
          <div className="wellness-card">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <h2 className="text-base font-bold text-navy-900">Filter by Date Range</h2>
                <p className="text-xs text-slate-500">
                  Showing {summary?.total_entries ?? 0} entries
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <input
                  type="date"
                  aria-label="Start date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="input-field w-auto py-1.5 text-xs"
                />
                <input
                  type="date"
                  aria-label="End date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  className="input-field w-auto py-1.5 text-xs"
                />
                {(startDate || endDate) && (
                  <button
                    type="button"
                    onClick={() => {
                      setStartDate('');
                      setEndDate('');
                    }}
                    className="btn-secondary py-1.5 text-xs"
                  >
                    Clear
                  </button>
                )}
              </div>
            </div>

            <div className="mt-4 grid gap-3 sm:grid-cols-3">
              <div className="rounded-xl bg-canvas p-3.5">
                <span className="text-xs text-slate-500">Average Mood</span>
                <p className="mt-1 text-lg font-bold text-navy-900">
                  {summary?.average_mood !== null && summary?.average_mood !== undefined
                    ? `${summary.average_mood} / 5`
                    : '—'}
                </p>
              </div>
              <div className="rounded-xl bg-canvas p-3.5">
                <span className="text-xs text-slate-500">Average Stress</span>
                <p className="mt-1 text-lg font-bold text-navy-900">
                  {summary?.average_stress !== null && summary?.average_stress !== undefined
                    ? `${summary.average_stress} / 5`
                    : '—'}
                </p>
              </div>
              <div className="rounded-xl bg-canvas p-3.5">
                <span className="text-xs text-slate-500">Average Sleep</span>
                <p className="mt-1 text-lg font-bold text-navy-900">
                  {summary?.average_sleep_hours !== null &&
                  summary?.average_sleep_hours !== undefined
                    ? `${summary.average_sleep_hours} hrs`
                    : '—'}
                </p>
              </div>
            </div>
          </div>

          {loading ? (
            <LoadingState label="Loading mood history..." />
          ) : error ? (
            <ErrorBanner message={error} onRetry={() => loadMoodData()} />
          ) : entries.length === 0 ? (
            <EmptyState
              title="No mood entries found"
              description="Submit your first check-in on the left to view mood, stress, sleep, and emotion charts."
            />
          ) : (
            <>
              <div className="grid gap-6 md:grid-cols-2">
                <div className="wellness-card">
                  <h3 className="mb-3 text-sm font-bold text-navy-900">Mood &amp; Stress Trend</h3>
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={chronologicalData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                        <YAxis domain={[1, 5]} ticks={[1, 2, 3, 4, 5]} tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Line
                          type="monotone"
                          dataKey="mood"
                          name="Mood"
                          stroke="#1F6F78"
                          strokeWidth={2.5}
                        />
                        <Line
                          type="monotone"
                          dataKey="stress"
                          name="Stress"
                          stroke="#7B6FA8"
                          strokeWidth={2}
                          connectNulls
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="wellness-card">
                  <h3 className="mb-3 text-sm font-bold text-navy-900">Emotion Distribution</h3>
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={emotionDistribution}
                          dataKey="value"
                          nameKey="name"
                          innerRadius={45}
                          outerRadius={75}
                          paddingAngle={3}
                        >
                          {emotionDistribution.map((item, idx) => (
                            <Cell key={item.name} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              <div className="wellness-card">
                <h3 className="mb-3 text-sm font-bold text-navy-900">Sleep Duration (Hours)</h3>
                <div className="h-48 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chronologicalData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                      <YAxis domain={[0, 12]} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="sleep" name="Sleep hrs" fill="#2B8A93" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="wellness-card">
                <h3 className="mb-3 text-sm font-bold text-navy-900">History</h3>
                <div className="space-y-2.5">
                  {entries.map((entry) => (
                    <div
                      key={entry.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200/80 p-3.5 text-sm"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="rounded-lg bg-teal-50 px-2.5 py-0.5 text-xs font-bold text-teal-800">
                            Mood {entry.score}/5
                          </span>
                          <span className="font-semibold capitalize text-navy-900">
                            {entry.emotion}
                          </span>
                        </div>
                        {entry.notes && (
                          <p className="mt-1 text-xs text-slate-600">{entry.notes}</p>
                        )}
                      </div>
                      <div className="text-right text-xs text-slate-500">
                        <p>{formatDateTime(entry.created_at)}</p>
                        <p>
                          {entry.stress_level !== null && entry.stress_level !== undefined
                            ? `Stress ${entry.stress_level}/5`
                            : 'Stress —'}{' '}
                          •{' '}
                          {entry.sleep_hours !== null && entry.sleep_hours !== undefined
                            ? `${entry.sleep_hours}h sleep`
                            : 'Sleep —'}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </section>
      </div>
    </AppLayout>
  );
};
