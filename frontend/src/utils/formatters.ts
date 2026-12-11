export const AGENT_CATALOG: Record<string, { label: string; responsibility: string }> = {
  emotional_support: {
    label: 'Emotional Support Agent',
    responsibility: 'Empathetic reflection and conversational continuity',
  },
  assessment: {
    label: 'Assessment Agent',
    responsibility: 'PHQ-9 and GAD-7 wellness screening interpretation',
  },
  behavioural_analysis: {
    label: 'Behavioural Analysis Agent',
    responsibility: 'Historical mood, sleep, and stress context',
  },
  voice_interaction: {
    label: 'Voice Interaction Agent',
    responsibility: 'Speech-to-text transcription and voice workflow',
  },
  risk_detection: {
    label: 'Risk Detection Agent',
    responsibility: 'Safety screening and supportive routing checks',
  },
  intervention: {
    label: 'Therapy and Intervention Agent',
    responsibility: 'Guided breathing, grounding, and CBT-inspired exercises',
  },
  personalisation: {
    label: 'Personalisation Agent',
    responsibility: 'Tailored recommendations aligned with user consent',
  },
};

export function getAgentMetadata(agentId: string): { label: string; responsibility: string } {
  return (
    AGENT_CATALOG[agentId] || {
      label: agentId
        .split('_')
        .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
        .join(' '),
      responsibility: 'Specialised orchestration step',
    }
  );
}

export function formatShortDate(isoString?: string | null): string {
  if (!isoString) return '—';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}

export function formatDateTime(isoString?: string | null): string {
  if (!isoString) return '—';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatDurationSeconds(totalSeconds: number): string {
  const mins = Math.floor(totalSeconds / 60);
  const secs = totalSeconds % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}
