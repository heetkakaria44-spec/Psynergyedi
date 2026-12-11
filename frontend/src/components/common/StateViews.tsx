import React from 'react';
import { AlertCircle, Info, Loader2, ShieldAlert } from 'lucide-react';

export const LoadingState: React.FC<{ label?: string }> = ({ label = 'Loading wellness data...' }) => (
  <div className="flex flex-col items-center justify-center gap-3 py-14 text-slate-500">
    <Loader2 className="h-7 w-7 animate-spin text-teal-600" />
    <p className="text-sm font-medium">{label}</p>
  </div>
);

export const ErrorBanner: React.FC<{
  message: string;
  onRetry?: () => void;
}> = ({ message, onRetry }) => (
  <div
    role="alert"
    className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
  >
    <div className="flex items-center gap-2.5">
      <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
      <span>{message}</span>
    </div>
    {onRetry && (
      <button
        type="button"
        onClick={onRetry}
        className="rounded-lg bg-white px-3 py-1 text-xs font-semibold text-rose-700 shadow-sm ring-1 ring-rose-200 hover:bg-rose-100"
      >
        Retry
      </button>
    )}
  </div>
);

export const EmptyState: React.FC<{
  icon?: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ icon, title, description, action }) => (
  <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-slate-50/60 px-6 py-10 text-center">
    <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-teal-50 text-teal-600">
      {icon || <Info className="h-5 w-5" />}
    </div>
    <h3 className="text-sm font-semibold text-navy-900">{title}</h3>
    <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const DisclaimerNotice: React.FC<{ compact?: boolean }> = ({ compact = false }) => (
  <div
    className={`flex items-start gap-2.5 rounded-xl border border-lavender-200 bg-lavender-50/70 text-navy-800 ${
      compact ? 'px-3.5 py-2.5 text-xs' : 'px-4 py-3.5 text-xs sm:text-sm'
    }`}
  >
    <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-lavender-600" />
    <p className="leading-relaxed">
      PSYNERGY AI is a supportive mental wellness prototype. It does not provide medical diagnoses,
      prescribe medication, or replace licensed mental healthcare professionals.
    </p>
  </div>
);
