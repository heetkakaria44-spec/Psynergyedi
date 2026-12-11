import React, { useCallback, useEffect, useState } from 'react';
import { BookOpen, Edit3, Loader2, Lock, Plus, Search, Trash2 } from 'lucide-react';
import { EmptyState, ErrorBanner, LoadingState } from '../components/common/StateViews';
import { AppLayout } from '../components/layout/AppLayout';
import { useAuth } from '../context/AuthContext';
import { ApiError } from '../services/apiClient';
import { journalService } from '../services/journalService';
import type { JournalEntry } from '../types';
import { formatDateTime } from '../utils/formatters';

const EMOTION_TAGS = ['', 'calm', 'reflective', 'grateful', 'stressed', 'anxious', 'low'];

export const JournalPage: React.FC = () => {
  const { user } = useAuth();
  const journalConsent = Boolean(user?.preferences?.journal_analysis_enabled);

  const [entries, setEntries] = useState<JournalEntry[]>([]);
  const [selected, setSelected] = useState<JournalEntry | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [search, setSearch] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  // Editor state
  const [editingId, setEditingId] = useState<string | null>(null);
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [emotion, setEmotion] = useState('');
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<JournalEntry | null>(null);

  const loadEntries = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const list = await journalService.listEntries(
          {
            search: search.trim() || undefined,
            start_date: startDate || undefined,
            end_date: endDate || undefined,
          },
          signal,
        );
        setEntries(list);
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setError(err instanceof ApiError ? err.detail : 'Failed to load journal entries.');
      } finally {
        setLoading(false);
      }
    },
    [search, startDate, endDate],
  );

  useEffect(() => {
    const controller = new AbortController();
    loadEntries(controller.signal);
    return () => controller.abort();
  }, [loadEntries]);

  const resetEditor = () => {
    setEditingId(null);
    setTitle('');
    setContent('');
    setEmotion('');
    setFormError(null);
  };

  const handleStartEdit = (entry: JournalEntry) => {
    setEditingId(entry.id);
    setTitle(entry.title);
    setContent(entry.content);
    setEmotion(entry.emotion || '');
    setSelected(entry);
    setFormError(null);
  };

  const handleSave = async (event: React.FormEvent) => {
    event.preventDefault();
    setFormError(null);

    if (!title.trim()) {
      setFormError('Please provide an entry title.');
      return;
    }
    if (!content.trim()) {
      setFormError('Please write your journal content before saving.');
      return;
    }

    setSaving(true);
    try {
      if (editingId) {
        const updated = await journalService.updateEntry(editingId, {
          title: title.trim(),
          content: content.trim(),
          emotion: emotion || null,
        });
        setSelected(updated);
      } else {
        const created = await journalService.createEntry({
          title: title.trim(),
          content: content.trim(),
          emotion: emotion || undefined,
        });
        setSelected(created);
      }
      resetEditor();
      await loadEntries();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.detail : 'Unable to save journal entry.');
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await journalService.deleteEntry(deleteTarget.id);
      if (selected?.id === deleteTarget.id) setSelected(null);
      if (editingId === deleteTarget.id) resetEditor();
      setDeleteTarget(null);
      await loadEntries();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to delete journal entry.');
      setDeleteTarget(null);
    }
  };

  return (
    <AppLayout
      title="Digital Journal"
      subtitle="Private reflections scoped exclusively to your account"
      actions={
        <button type="button" onClick={resetEditor} className="btn-primary">
          <Plus className="h-4 w-4" />
          <span>New Entry</span>
        </button>
      }
    >
      <div className="space-y-6">
        {/* Privacy Notice */}
        <div className="flex items-start gap-2.5 rounded-xl border border-teal-200/80 bg-teal-50/70 px-4 py-3 text-xs text-navy-900">
          <Lock className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" />
          <p className="leading-relaxed">
            Your journal entries are private to your account. Automated journal pattern analysis is
            currently{' '}
            <span className="font-semibold">{journalConsent ? 'enabled' : 'disabled'}</span> in
            your privacy preferences and can be changed anytime in Settings.
          </p>
        </div>

        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left: Search + List */}
          <aside className="wellness-card space-y-4 lg:col-span-5">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search title or content..."
                className="input-field pl-10"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <input
                type="date"
                aria-label="Filter start date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="input-field py-1.5 text-xs"
              />
              <input
                type="date"
                aria-label="Filter end date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="input-field py-1.5 text-xs"
              />
            </div>

            {loading ? (
              <LoadingState label="Loading journal entries..." />
            ) : error ? (
              <ErrorBanner message={error} onRetry={() => loadEntries()} />
            ) : entries.length === 0 ? (
              <EmptyState
                icon={<BookOpen className="h-5 w-5" />}
                title="No journal entries found"
                description="Write your first private reflection using the editor."
              />
            ) : (
              <div className="max-h-[460px] space-y-2.5 overflow-y-auto pr-1">
                {entries.map((entry) => (
                  <div
                    key={entry.id}
                    className={`rounded-xl border p-3.5 transition-colors ${
                      selected?.id === entry.id
                        ? 'border-teal-500 bg-teal-50/40'
                        : 'border-slate-200/80 bg-white hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => setSelected(entry)}
                        className="min-w-0 flex-1 text-left"
                      >
                        <h3 className="truncate text-sm font-semibold text-navy-900">
                          {entry.title}
                        </h3>
                        <p className="mt-0.5 text-[11px] text-slate-400">
                          {formatDateTime(entry.created_at)}
                        </p>
                      </button>

                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          aria-label={`Edit ${entry.title}`}
                          onClick={() => handleStartEdit(entry)}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-navy-900"
                        >
                          <Edit3 className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          aria-label={`Delete ${entry.title}`}
                          onClick={() => setDeleteTarget(entry)}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                    <p className="mt-1.5 line-clamp-2 text-xs text-slate-600">{entry.content}</p>
                    {entry.emotion && (
                      <span className="mt-2 inline-block rounded-md bg-lavender-100 px-2 py-0.5 text-[11px] font-medium capitalize text-lavender-600">
                        {entry.emotion}
                      </span>
                    )}
                  </div>
                ))}
              </div>
            )}
          </aside>

          {/* Right: Editor & Reader */}
          <section className="space-y-6 lg:col-span-7">
            <div className="wellness-card">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-base font-bold text-navy-900">
                  {editingId ? 'Edit Journal Entry' : 'Write New Entry'}
                </h2>
                {editingId && (
                  <button
                    type="button"
                    onClick={resetEditor}
                    className="text-xs font-semibold text-slate-500 hover:text-navy-900"
                  >
                    Cancel edit
                  </button>
                )}
              </div>

              {formError && (
                <div className="mb-4">
                  <ErrorBanner message={formError} />
                </div>
              )}

              <form onSubmit={handleSave} className="space-y-4">
                <div>
                  <label
                    htmlFor="journal-title"
                    className="block text-xs font-semibold text-navy-800"
                  >
                    Title
                  </label>
                  <input
                    id="journal-title"
                    type="text"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="Today's reflection"
                    className="input-field mt-1.5"
                    maxLength={200}
                    required
                  />
                </div>

                <div>
                  <label
                    htmlFor="journal-emotion"
                    className="block text-xs font-semibold text-navy-800"
                  >
                    Emotion tag (optional)
                  </label>
                  <select
                    id="journal-emotion"
                    value={emotion}
                    onChange={(e) => setEmotion(e.target.value)}
                    className="input-field mt-1.5 capitalize"
                  >
                    {EMOTION_TAGS.map((tag) => (
                      <option key={tag || 'none'} value={tag}>
                        {tag ? tag : 'No emotion tag'}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <div className="flex items-center justify-between">
                    <label
                      htmlFor="journal-content"
                      className="block text-xs font-semibold text-navy-800"
                    >
                      Reflection
                    </label>
                    <span className="text-[11px] text-slate-400">
                      {content.length} / 20,000 characters
                    </span>
                  </div>
                  <textarea
                    id="journal-content"
                    rows={7}
                    value={content}
                    onChange={(e) => setContent(e.target.value)}
                    placeholder="Write freely at your own pace..."
                    className="input-field mt-1.5"
                    maxLength={20000}
                    required
                  />
                </div>

                <button type="submit" disabled={saving} className="btn-primary">
                  {saving && <Loader2 className="h-4 w-4 animate-spin" />}
                  <span>
                    {saving ? 'Saving...' : editingId ? 'Save Changes' : 'Save Journal Entry'}
                  </span>
                </button>
              </form>
            </div>

            {selected && (
              <div className="wellness-card">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <h3 className="text-base font-bold text-navy-900">{selected.title}</h3>
                    <p className="mt-0.5 text-xs text-slate-400">
                      Created {formatDateTime(selected.created_at)}
                      {selected.updated_at ? ` • Updated ${formatDateTime(selected.updated_at)}` : ''}
                    </p>
                  </div>
                  {selected.emotion && (
                    <span className="rounded-lg bg-lavender-100 px-2.5 py-1 text-xs font-semibold capitalize text-lavender-600">
                      {selected.emotion}
                    </span>
                  )}
                </div>
                <p className="mt-4 whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
                  {selected.content}
                </p>
              </div>
            )}
          </section>
        </div>

        {/* Delete Confirmation Modal */}
        {deleteTarget && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-900/40 p-4">
            <div className="wellness-card w-full max-w-md">
              <h3 className="text-base font-bold text-navy-900">Delete journal entry?</h3>
              <p className="mt-2 text-sm text-slate-600">
                Are you sure you want to permanently delete &ldquo;{deleteTarget.title}&rdquo;? This
                action cannot be undone.
              </p>
              <div className="mt-5 flex justify-end gap-2.5">
                <button
                  type="button"
                  onClick={() => setDeleteTarget(null)}
                  className="btn-secondary"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleConfirmDelete}
                  className="rounded-xl bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700"
                >
                  Delete Entry
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </AppLayout>
  );
};
