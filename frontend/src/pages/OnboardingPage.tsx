import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, ArrowRight, CheckCircle2, Loader2, ShieldCheck, Sparkles } from 'lucide-react';
import { ErrorBanner } from '../components/common/StateViews';
import { useAuth } from '../context/AuthContext';
import { ApiError } from '../services/apiClient';

const GOAL_OPTIONS = [
  'Academic & exam stress management',
  'Workplace stress & focus',
  'Sleep & daily routine consistency',
  'Emotional reflection & self-awareness',
  'Anxiety coping & grounding',
];

const INTERVENTION_OPTIONS = [
  { id: 'breathing', label: 'Guided breathing exercises' },
  { id: 'grounding', label: 'Grounding techniques' },
  { id: 'mindfulness', label: 'Mindfulness practices' },
  { id: 'journaling', label: 'Guided journaling prompts' },
  { id: 'cbt_reflection', label: 'CBT-inspired reflection' },
  { id: 'sleep_hygiene', label: 'Sleep & routine planning' },
];

export const OnboardingPage: React.FC = () => {
  const { user, updateProfile } = useAuth();
  const navigate = useNavigate();

  const [step, setStep] = useState(1);
  const [preferredName, setPreferredName] = useState(
    user?.preferences?.preferred_name || user?.name || '',
  );
  const [wellnessGoals, setWellnessGoals] = useState<string[]>([]);
  const [preferredInterventions, setPreferredInterventions] = useState<string[]>([]);

  // Sensitive-data permissions are strictly opt-in (false by default).
  const [memoryEnabled, setMemoryEnabled] = useState(false);
  const [journalAnalysisEnabled, setJournalAnalysisEnabled] = useState(false);
  const [externalAiConsent, setExternalAiConsent] = useState(false);
  const [voiceProcessingConsent, setVoiceProcessingConsent] = useState(false);
  const [checkinEnabled, setCheckinEnabled] = useState(
    Boolean(user?.preferences?.checkin_enabled),
  );
  const [checkinCadence, setCheckinCadence] = useState<'daily' | 'weekly' | 'manual'>('daily');

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggleItem = (list: string[], value: string, setter: (next: string[]) => void) => {
    if (list.includes(value)) {
      setter(list.filter((item) => item !== value));
    } else {
      setter([...list, value]);
    }
  };

  const handleFinish = async () => {
    setError(null);
    setSubmitting(true);
    try {
      await updateProfile({
        onboarding_completed: true,
        preferred_name: preferredName.trim() || null,
        wellness_goals: wellnessGoals,
        preferred_interventions: preferredInterventions,
        memory_enabled: memoryEnabled,
        journal_analysis_enabled: journalAnalysisEnabled,
        external_ai_consent: externalAiConsent,
        voice_processing_consent: voiceProcessingConsent,
        checkin_enabled: checkinEnabled,
        checkin_preferences: { cadence: checkinCadence },
      });
      navigate('/dashboard', { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail);
      } else {
        setError('Unable to save onboarding preferences right now.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-canvas px-4 py-10 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-2xl">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-navy-900 text-teal-100">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold text-navy-900">Personalise PSYNERGY AI</h1>
              <p className="text-xs text-slate-500">Step {step} of 3</p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => navigate('/dashboard')}
            className="text-xs font-semibold text-slate-500 hover:text-navy-900"
          >
            Skip to dashboard
          </button>
        </div>

        {/* Progress Bar */}
        <div className="mt-5 grid grid-cols-3 gap-2">
          {[1, 2, 3].map((idx) => (
            <div
              key={idx}
              className={`h-2 rounded-full transition-colors ${
                idx <= step ? 'bg-teal-600' : 'bg-slate-200'
              }`}
            />
          ))}
        </div>

        <div className="wellness-card mt-6">
          {error && (
            <div className="mb-4">
              <ErrorBanner message={error} />
            </div>
          )}

          {step === 1 && (
            <div className="space-y-5">
              <div>
                <h2 className="text-lg font-bold text-navy-900">
                  How should PSYNERGY AI address you?
                </h2>
                <p className="mt-1 text-sm text-slate-500">
                  Optional preferences help tailor check-ins and supportive activities.
                </p>
              </div>

              <div>
                <label
                  htmlFor="preferred-name"
                  className="block text-xs font-semibold text-navy-800"
                >
                  Preferred name
                </label>
                <input
                  id="preferred-name"
                  type="text"
                  value={preferredName}
                  onChange={(e) => setPreferredName(e.target.value)}
                  placeholder="How you'd like to be greeted"
                  className="input-field mt-1.5"
                />
              </div>

              <div>
                <p className="text-xs font-semibold text-navy-800">
                  General wellness goals (select any that fit)
                </p>
                <div className="mt-2.5 flex flex-wrap gap-2">
                  {GOAL_OPTIONS.map((goal) => {
                    const selected = wellnessGoals.includes(goal);
                    return (
                      <button
                        key={goal}
                        type="button"
                        onClick={() => toggleItem(wellnessGoals, goal, setWellnessGoals)}
                        className={`rounded-xl border px-3.5 py-2 text-xs font-medium transition-colors ${
                          selected
                            ? 'border-teal-600 bg-teal-50 text-teal-700'
                            : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                        }`}
                      >
                        {goal}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-5">
              <div>
                <h2 className="text-lg font-bold text-navy-900">Preferred wellness activities</h2>
                <p className="mt-1 text-sm text-slate-500">
                  Choose exercises you find helpful. You can change these anytime in Settings.
                </p>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                {INTERVENTION_OPTIONS.map((option) => {
                  const selected = preferredInterventions.includes(option.id);
                  return (
                    <button
                      key={option.id}
                      type="button"
                      onClick={() =>
                        toggleItem(preferredInterventions, option.id, setPreferredInterventions)
                      }
                      className={`flex items-center justify-between rounded-xl border p-3.5 text-left text-sm font-medium transition-colors ${
                        selected
                          ? 'border-teal-600 bg-teal-50 text-teal-800'
                          : 'border-slate-200 bg-white text-navy-800 hover:bg-slate-50'
                      }`}
                    >
                      <span>{option.label}</span>
                      {selected && <CheckCircle2 className="h-4 w-4 text-teal-600" />}
                    </button>
                  );
                })}
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-semibold text-navy-900">In-app wellness check-ins</p>
                    <p className="text-xs text-slate-500">
                      Show gentle check-in prompts when you open your dashboard.
                    </p>
                  </div>
                  <input
                    type="checkbox"
                    aria-label="Enable wellness check-ins"
                    checked={checkinEnabled}
                    onChange={(e) => setCheckinEnabled(e.target.checked)}
                    className="h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                </div>
                {checkinEnabled && (
                  <div className="mt-3 flex items-center gap-2">
                    {(['daily', 'weekly', 'manual'] as const).map((cadence) => (
                      <button
                        key={cadence}
                        type="button"
                        onClick={() => setCheckinCadence(cadence)}
                        className={`rounded-lg px-3 py-1 text-xs font-semibold capitalize ${
                          checkinCadence === cadence
                            ? 'bg-navy-900 text-white'
                            : 'bg-white text-slate-600 ring-1 ring-slate-200'
                        }`}
                      >
                        {cadence}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-4">
              <div className="flex items-start gap-2.5">
                <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-lavender-600" />
                <div>
                  <h2 className="text-lg font-bold text-navy-900">Privacy &amp; Consent Controls</h2>
                  <p className="mt-1 text-sm text-slate-500">
                    All sensitive-data processing options are opt-in. Declining any option never
                    blocks core mood tracking, journaling, or standard text support.
                  </p>
                </div>
              </div>

              <div className="space-y-3 pt-2">
                <label className="flex cursor-pointer items-start justify-between gap-4 rounded-xl border border-slate-200 p-4 hover:bg-slate-50/60">
                  <div>
                    <span className="block text-sm font-semibold text-navy-900">
                      Conversation memory
                    </span>
                    <span className="mt-0.5 block text-xs text-slate-500">
                      Allow the orchestration workflow to incorporate authorised past conversation
                      context.
                    </span>
                  </div>
                  <input
                    type="checkbox"
                    checked={memoryEnabled}
                    onChange={(e) => setMemoryEnabled(e.target.checked)}
                    className="mt-1 h-4 w-4 rounded border-slate-300 text-teal-600"
                  />
                </label>

                <label className="flex cursor-pointer items-start justify-between gap-4 rounded-xl border border-slate-200 p-4 hover:bg-slate-50/60">
                  <div>
                    <span className="block text-sm font-semibold text-navy-900">
                      Journal pattern analysis
                    </span>
                    <span className="mt-0.5 block text-xs text-slate-500">
                      Allow the Behavioural Analysis Agent to include journal themes in insights.
                    </span>
                  </div>
                  <input
                    type="checkbox"
                    checked={journalAnalysisEnabled}
                    onChange={(e) => setJournalAnalysisEnabled(e.target.checked)}
                    className="mt-1 h-4 w-4 rounded border-slate-300 text-teal-600"
                  />
                </label>

                <label className="flex cursor-pointer items-start justify-between gap-4 rounded-xl border border-slate-200 p-4 hover:bg-slate-50/60">
                  <div>
                    <span className="block text-sm font-semibold text-navy-900">
                      External AI provider consent
                    </span>
                    <span className="mt-0.5 block text-xs text-slate-500">
                      Permit sending conversation prompts when an external LLM provider is
                      configured.
                    </span>
                  </div>
                  <input
                    type="checkbox"
                    checked={externalAiConsent}
                    onChange={(e) => setExternalAiConsent(e.target.checked)}
                    className="mt-1 h-4 w-4 rounded border-slate-300 text-teal-600"
                  />
                </label>

                <label className="flex cursor-pointer items-start justify-between gap-4 rounded-xl border border-slate-200 p-4 hover:bg-slate-50/60">
                  <div>
                    <span className="block text-sm font-semibold text-navy-900">
                      Voice processing consent
                    </span>
                    <span className="mt-0.5 block text-xs text-slate-500">
                      Enable microphone recording upload for speech-to-text transcription. Audio
                      files are not stored permanently by default.
                    </span>
                  </div>
                  <input
                    type="checkbox"
                    checked={voiceProcessingConsent}
                    onChange={(e) => setVoiceProcessingConsent(e.target.checked)}
                    className="mt-1 h-4 w-4 rounded border-slate-300 text-teal-600"
                  />
                </label>
              </div>
            </div>
          )}

          {/* Footer Navigation */}
          <div className="mt-8 flex items-center justify-between border-t border-slate-100 pt-5">
            {step > 1 ? (
              <button
                type="button"
                onClick={() => setStep((s) => s - 1)}
                className="btn-secondary"
              >
                <ArrowLeft className="h-4 w-4" />
                <span>Previous</span>
              </button>
            ) : (
              <span />
            )}

            {step < 3 ? (
              <button
                type="button"
                onClick={() => setStep((s) => s + 1)}
                className="btn-primary"
              >
                <span>Continue</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            ) : (
              <button
                type="button"
                disabled={submitting}
                onClick={handleFinish}
                className="btn-primary"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                <span>{submitting ? 'Saving preferences...' : 'Finish & Open Dashboard'}</span>
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
