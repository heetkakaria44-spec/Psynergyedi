import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Loader2, LogOut, Save, Trash2 } from 'lucide-react';
import { ErrorBanner } from '../components/common/StateViews';
import { AppLayout } from '../components/layout/AppLayout';
import { useAuth } from '../context/AuthContext';
import { ApiError } from '../services/apiClient';

function toStringArray(value: unknown): string[] {
  if (Array.isArray(value)) return value.map(String);
  if (typeof value === 'string' && value.trim()) {
    try {
      const parsed = JSON.parse(value);
      if (Array.isArray(parsed)) return parsed.map(String);
    } catch {
      return value
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
    }
  }
  return [];
}

export const SettingsPage: React.FC = () => {
  const { user, refreshUser, updateProfile, logout, deleteAccount } = useAuth();
  const navigate = useNavigate();

  const [preferredName, setPreferredName] = useState('');
  const [goalsText, setGoalsText] = useState('');
  const [activitiesText, setActivitiesText] = useState('');
  const [memoryEnabled, setMemoryEnabled] = useState(false);
  const [journalAnalysisEnabled, setJournalAnalysisEnabled] = useState(false);
  const [externalAiConsent, setExternalAiConsent] = useState(false);
  const [voiceProcessingConsent, setVoiceProcessingConsent] = useState(false);
  const [checkinEnabled, setCheckinEnabled] = useState(true);

  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [deleteConfirmInput, setDeleteConfirmInput] = useState('');
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  useEffect(() => {
    if (!user) return;
    const prefs = user.preferences || {};
    setPreferredName(prefs.preferred_name || '');
    setGoalsText(toStringArray(prefs.wellness_goals).join(', '));
    setActivitiesText(toStringArray(prefs.preferred_interventions).join(', '));
    setMemoryEnabled(Boolean(prefs.memory_enabled));
    setJournalAnalysisEnabled(Boolean(prefs.journal_analysis_enabled));
    setExternalAiConsent(Boolean(prefs.external_ai_consent));
    setVoiceProcessingConsent(Boolean(prefs.voice_processing_consent));
    setCheckinEnabled(prefs.checkin_enabled !== false);
  }, [user]);

  const handleSave = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setSavedNotice(null);

    try {
      await updateProfile({
        preferred_name: preferredName.trim() || null,
        wellness_goals: goalsText
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        preferred_interventions: activitiesText
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        memory_enabled: memoryEnabled,
        journal_analysis_enabled: journalAnalysisEnabled,
        external_ai_consent: externalAiConsent,
        voice_processing_consent: voiceProcessingConsent,
        checkin_enabled: checkinEnabled,
      });
      setSavedNotice('Preferences and privacy settings updated.');
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteAccount = async () => {
    if (deleteConfirmInput !== 'DELETE') return;
    setDeleting(true);
    setError(null);
    try {
      await deleteAccount();
      navigate('/', { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to delete account.');
      setDeleting(false);
      setConfirmDeleteOpen(false);
    }
  };

  return (
    <AppLayout
      title="Settings & Privacy"
      subtitle="Manage your profile, check-in preferences, and data processing consent"
    >
      <div className="mx-auto max-w-3xl space-y-6">
        {savedNotice && (
          <div className="flex items-center gap-2 rounded-xl border border-teal-200 bg-teal-50 px-4 py-3 text-xs font-medium text-teal-800">
            <CheckCircle2 className="h-4 w-4 text-teal-600" />
            <span>{savedNotice}</span>
          </div>
        )}
        {error && <ErrorBanner message={error} />}

        <form onSubmit={handleSave} className="space-y-6">
          {/* Profile */}
          <section className="wellness-card space-y-4">
            <h2 className="text-base font-bold text-navy-900">Account Profile</h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <span className="block text-xs font-semibold text-slate-500">Account Name</span>
                <p className="mt-1 text-sm font-medium text-navy-900">{user?.name}</p>
              </div>
              <div>
                <span className="block text-xs font-semibold text-slate-500">Email</span>
                <p className="mt-1 text-sm font-medium text-navy-900">{user?.email}</p>
              </div>
            </div>

            <div>
              <label htmlFor="pref-name" className="block text-xs font-semibold text-navy-800">
                Preferred Name
              </label>
              <input
                id="pref-name"
                type="text"
                value={preferredName}
                onChange={(e) => setPreferredName(e.target.value)}
                placeholder="Optional greeting name"
                className="input-field mt-1.5"
              />
            </div>

            <div>
              <label htmlFor="goals" className="block text-xs font-semibold text-navy-800">
                Wellness Goals (comma-separated)
              </label>
              <input
                id="goals"
                type="text"
                value={goalsText}
                onChange={(e) => setGoalsText(e.target.value)}
                placeholder="Sleep consistency, Academic stress management"
                className="input-field mt-1.5"
              />
            </div>

            <div>
              <label htmlFor="activities" className="block text-xs font-semibold text-navy-800">
                Preferred Activities (comma-separated)
              </label>
              <input
                id="activities"
                type="text"
                value={activitiesText}
                onChange={(e) => setActivitiesText(e.target.value)}
                placeholder="breathing, grounding, mindfulness"
                className="input-field mt-1.5"
              />
            </div>
          </section>

          {/* Privacy & Consent */}
          <section className="wellness-card space-y-4">
            <div>
              <h2 className="text-base font-bold text-navy-900">Privacy &amp; AI Consent</h2>
              <p className="mt-1 text-xs text-slate-500">
                Optional capabilities are strictly opt-in. Turning them off keeps core tracking and
                text chat fully functional.
              </p>
            </div>

            <label className="flex cursor-pointer items-start justify-between gap-4 rounded-xl border border-slate-200 p-3.5">
              <div>
                <span className="block text-sm font-semibold text-navy-900">
                  Conversation Memory
                </span>
                <span className="text-xs text-slate-500">
                  Allows the orchestration workflow to recall authorised previous session context.
                </span>
              </div>
              <input
                type="checkbox"
                checked={memoryEnabled}
                onChange={(e) => setMemoryEnabled(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-slate-300 text-teal-600"
              />
            </label>

            <label className="flex cursor-pointer items-start justify-between gap-4 rounded-xl border border-slate-200 p-3.5">
              <div>
                <span className="block text-sm font-semibold text-navy-900">
                  Journal Pattern Analysis
                </span>
                <span className="text-xs text-slate-500">
                  Allows behavioural analytics to incorporate themes from your journal entries.
                </span>
              </div>
              <input
                type="checkbox"
                checked={journalAnalysisEnabled}
                onChange={(e) => setJournalAnalysisEnabled(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-slate-300 text-teal-600"
              />
            </label>

            <label className="flex cursor-pointer items-start justify-between gap-4 rounded-xl border border-slate-200 p-3.5">
              <div>
                <span className="block text-sm font-semibold text-navy-900">
                  External AI Provider Consent
                </span>
                <span className="text-xs text-slate-500">
                  Permits sending conversation prompts to an external LLM provider if configured.
                </span>
              </div>
              <input
                type="checkbox"
                checked={externalAiConsent}
                onChange={(e) => setExternalAiConsent(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-slate-300 text-teal-600"
              />
            </label>

            <label className="flex cursor-pointer items-start justify-between gap-4 rounded-xl border border-slate-200 p-3.5">
              <div>
                <span className="block text-sm font-semibold text-navy-900">
                  Voice Processing Consent
                </span>
                <span className="text-xs text-slate-500">
                  Allows microphone capture and transcription via the Voice Interaction Agent.
                </span>
              </div>
              <input
                type="checkbox"
                checked={voiceProcessingConsent}
                onChange={(e) => setVoiceProcessingConsent(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-slate-300 text-teal-600"
              />
            </label>

            <label className="flex cursor-pointer items-start justify-between gap-4 rounded-xl border border-slate-200 p-3.5">
              <div>
                <span className="block text-sm font-semibold text-navy-900">
                  In-App Wellness Check-Ins
                </span>
                <span className="text-xs text-slate-500">
                  Display daily check-in reminders inside the authenticated dashboard.
                </span>
              </div>
              <input
                type="checkbox"
                checked={checkinEnabled}
                onChange={(e) => setCheckinEnabled(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-slate-300 text-teal-600"
              />
            </label>

            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Save className="h-4 w-4" />
              )}
              <span>{saving ? 'Saving...' : 'Save Settings'}</span>
            </button>
          </section>
        </form>

        {/* Session & Danger Zone */}
        <section className="wellness-card space-y-4 border-rose-200/70">
          <h2 className="text-base font-bold text-navy-900">Session &amp; Account Management</h2>
          <p className="text-xs text-slate-500">
            Authentication tokens are kept in memory only and automatically clear when you close or
            refresh the browser tab.
          </p>

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => {
                logout();
                navigate('/login');
              }}
              className="btn-secondary"
            >
              <LogOut className="h-4 w-4" />
              <span>Sign out</span>
            </button>

            <button
              type="button"
              onClick={() => setConfirmDeleteOpen(true)}
              className="inline-flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm font-semibold text-rose-700 hover:bg-rose-100"
            >
              <Trash2 className="h-4 w-4" />
              <span>Delete Account</span>
            </button>
          </div>
        </section>

        {confirmDeleteOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-900/40 p-4">
            <div className="wellness-card w-full max-w-md">
              <div className="flex items-center gap-2 text-rose-700">
                <AlertTriangle className="h-5 w-5" />
                <h3 className="text-base font-bold">Permanently delete account?</h3>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-slate-600">
                This deletes your account and associated mood, journal, conversation, and assessment
                records. Type <strong>DELETE</strong> below to confirm.
              </p>
              <input
                type="text"
                value={deleteConfirmInput}
                onChange={(e) => setDeleteConfirmInput(e.target.value)}
                placeholder="Type DELETE"
                className="input-field mt-3"
              />
              <div className="mt-4 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setConfirmDeleteOpen(false);
                    setDeleteConfirmInput('');
                  }}
                  className="btn-secondary"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={deleteConfirmInput !== 'DELETE' || deleting}
                  onClick={handleDeleteAccount}
                  className="rounded-xl bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700 disabled:opacity-50"
                >
                  {deleting ? 'Deleting...' : 'Confirm Delete'}
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </AppLayout>
  );
};
