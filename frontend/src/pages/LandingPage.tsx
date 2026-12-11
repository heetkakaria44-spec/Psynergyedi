import React from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  BarChart3,
  Bot,
  ClipboardCheck,
  HeartHandshake,
  Lock,
  MessageSquareHeart,
  Mic,
  ShieldCheck,
  Sparkles,
  UserCheck,
} from 'lucide-react';
import { DisclaimerNotice } from '../components/common/StateViews';
import { useAuth } from '../context/AuthContext';

const SEVEN_AGENTS = [
  {
    name: '1. Emotional Support Agent',
    description:
      'Interprets emotional context, maintains conversational continuity, and retrieves reviewed wellness guidance.',
    icon: <MessageSquareHeart className="h-5 w-5 text-teal-600" />,
  },
  {
    name: '2. Assessment Agent',
    description:
      'Delivers validated PHQ-9 and GAD-7 questionnaires with clear non-diagnostic screening explanations.',
    icon: <ClipboardCheck className="h-5 w-5 text-teal-600" />,
  },
  {
    name: '3. Behavioural Analysis Agent',
    description:
      'Examines longitudinal mood, sleep, stress, and consented journal trends to surface weekly insights.',
    icon: <BarChart3 className="h-5 w-5 text-teal-600" />,
  },
  {
    name: '4. Voice Interaction Agent',
    description:
      'Transcribes voice recordings into text using speech-to-text and routes them through the shared pipeline.',
    icon: <Mic className="h-5 w-5 text-teal-600" />,
  },
  {
    name: '5. Risk Detection Agent',
    description:
      'Screens messages and assessment responses for safety concerns and triggers supportive routing first.',
    icon: <ShieldCheck className="h-5 w-5 text-lavender-600" />,
  },
  {
    name: '6. Therapy and Intervention Agent',
    description:
      'Guides breathing, grounding, mindfulness, and CBT-inspired reflective exercises tailored to your needs.',
    icon: <HeartHandshake className="h-5 w-5 text-teal-600" />,
  },
  {
    name: '7. Personalisation Agent',
    description:
      'Adapts wellness recommendations and optional check-ins based on your goals, feedback, and privacy consent.',
    icon: <UserCheck className="h-5 w-5 text-lavender-600" />,
  },
];

export const LandingPage: React.FC = () => {
  const { isAuthenticated } = useAuth();

  return (
    <div className="min-h-screen bg-canvas text-navy-900">
      {/* Top Navigation */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4 sm:px-6 lg:px-8">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-navy-900 text-teal-100">
              <Sparkles className="h-5 w-5" />
            </div>
            <span className="text-base font-bold tracking-tight text-navy-900">PSYNERGY AI</span>
          </Link>

          <nav className="hidden items-center gap-7 text-sm font-medium text-slate-600 md:flex">
            <a href="#features" className="hover:text-navy-900">
              Features
            </a>
            <a href="#agents" className="hover:text-navy-900">
              Seven-Agent System
            </a>
            <a href="#safety" className="hover:text-navy-900">
              Privacy &amp; Safety
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            {isAuthenticated ? (
              <Link to="/dashboard" className="btn-primary">
                Open Dashboard
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link to="/login" className="btn-secondary">
                  Sign in
                </Link>
                <Link to="/register" className="btn-primary">
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden bg-gradient-to-b from-white via-teal-50/30 to-canvas py-16 sm:py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-3xl text-center">
            <span className="inline-flex items-center gap-2 rounded-full border border-lavender-200 bg-lavender-50 px-3.5 py-1 text-xs font-semibold text-lavender-600">
              <Bot className="h-3.5 w-3.5" />
              Coordinated Multi-Agent Psychological Support Platform
            </span>
            <h1 className="mt-6 text-4xl font-bold tracking-tight text-navy-900 sm:text-5xl">
              Thoughtful mental wellness support, unified by seven specialised AI agents.
            </h1>
            <p className="mt-5 text-base leading-relaxed text-slate-600 sm:text-lg">
              PSYNERGY AI connects empathetic conversation, mood and sleep tracking, private
              journaling, PHQ-9 &amp; GAD-7 screenings, voice input, and personalised interventions
              inside one transparent, safety-first platform.
            </p>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-3.5">
              <Link to="/register" className="btn-primary px-6 py-3 text-base">
                Create Free Account
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link to="/login" className="btn-secondary px-6 py-3 text-base">
                Sign In to Continue
              </Link>
            </div>
            <div className="mt-8 text-left">
              <DisclaimerNotice compact />
            </div>
          </div>
        </div>
      </section>

      {/* Core Platform Capabilities */}
      <section id="features" className="py-16 sm:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <h2 className="text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
              Built for longitudinal clarity, not disposable chat
            </h2>
            <p className="mt-2 text-sm text-slate-600 sm:text-base">
              Every module shares authorised user context while keeping your privacy preferences
              under your explicit control.
            </p>
          </div>

          <div className="mt-10 grid gap-6 md:grid-cols-2 lg:grid-cols-4">
            <div className="wellness-card">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-50 text-teal-600">
                <Activity className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-base font-semibold text-navy-900">Mood &amp; Sleep Tracking</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                Log daily mood, emotions, stress levels, and sleep duration to spot patterns over
                days and weeks.
              </p>
            </div>

            <div className="wellness-card">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-lavender-50 text-lavender-600">
                <ClipboardCheck className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-base font-semibold text-navy-900">
                Psychological Screening
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                Complete structured PHQ-9 and GAD-7 check-ins with clear, non-diagnostic scoring
                explanations and history.
              </p>
            </div>

            <div className="wellness-card">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-50 text-teal-600">
                <Mic className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-base font-semibold text-navy-900">
                Voice &amp; Text Support
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                Speak naturally using browser microphone capture and speech-to-text transcription,
                or type directly with optional spoken replies.
              </p>
            </div>

            <div className="wellness-card">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-lavender-50 text-lavender-600">
                <HeartHandshake className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-base font-semibold text-navy-900">
                Personalised Interventions
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                Follow guided breathing, grounding, mindfulness, and CBT-inspired reflections
                adapted to your goals and feedback.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Seven-Agent Architecture */}
      <section id="agents" className="border-y border-slate-200/80 bg-white py-16 sm:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <h2 className="text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
              Seven-Agent LangGraph Orchestration
            </h2>
            <p className="mt-2 text-sm text-slate-600 sm:text-base">
              Conversations route through a central safety-first workflow that activates only the
              agents needed for your message and transparently reports which agents participated.
            </p>
          </div>

          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {SEVEN_AGENTS.map((agent) => (
              <div
                key={agent.name}
                className="rounded-2xl border border-slate-200/80 bg-canvas/70 p-5 transition-colors hover:border-teal-200 hover:bg-white"
              >
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white shadow-sm ring-1 ring-slate-200/70">
                  {agent.icon}
                </div>
                <h3 className="mt-4 text-sm font-bold text-navy-900">{agent.name}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{agent.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Privacy and Safety */}
      <section id="safety" className="py-16 sm:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid gap-8 lg:grid-cols-2">
            <div className="wellness-card">
              <div className="flex items-center gap-2.5 text-navy-900">
                <Lock className="h-5 w-5 text-teal-600" />
                <h3 className="text-lg font-bold">Consent-First Privacy Controls</h3>
              </div>
              <p className="mt-3 text-sm leading-relaxed text-slate-600">
                Conversation memory, automated journal analysis, voice transcription, and external
                AI processing are strictly opt-in. You can update your consent settings or delete
                your account and associated records at any time from Settings.
              </p>
            </div>

            <div className="wellness-card">
              <div className="flex items-center gap-2.5 text-navy-900">
                <ShieldCheck className="h-5 w-5 text-lavender-600" />
                <h3 className="text-lg font-bold">Safety Routing &amp; Boundaries</h3>
              </div>
              <p className="mt-3 text-sm leading-relaxed text-slate-600">
                Every interaction passes through the Risk Detection Agent before ordinary dialogue.
                When signs of immediate distress appear, PSYNERGY AI prioritises supportive human
                resources and guidance. This platform is an academic wellness prototype and never
                replaces professional care.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-white py-8">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 text-xs text-slate-500 sm:flex-row sm:px-6 lg:px-8">
          <p className="font-medium text-navy-800">
            PSYNERGY AI — Multi-Agent Psychological Support &amp; Mental Wellness Prototype
          </p>
          <div className="flex items-center gap-5">
            <Link to="/login" className="hover:text-navy-900">
              Sign in
            </Link>
            <Link to="/register" className="hover:text-navy-900">
              Register
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
};
