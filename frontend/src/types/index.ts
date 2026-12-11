export interface User {
  id: string;
  name: string;
  email: string;
  is_active?: boolean;
  created_at?: string;
  updated_at?: string;
  onboarding_completed?: boolean;
  preferences?: UserPreference;
}

export interface UserPreference {
  onboarding_completed?: boolean;
  preferred_name?: string | null;
  wellness_goals?: string[] | string | null;
  preferred_interventions?: string[] | string | null;
  memory_enabled?: boolean;
  journal_analysis_enabled?: boolean;
  external_ai_consent?: boolean;
  voice_processing_consent?: boolean;
  checkin_enabled?: boolean;
  checkin_preferences?: Record<string, unknown> | string | null;
}

export interface UserUpdatePayload {
  name?: string;
  onboarding_completed?: boolean;
  preferred_name?: string | null;
  wellness_goals?: string[] | null;
  preferred_interventions?: string[] | null;
  memory_enabled?: boolean;
  journal_analysis_enabled?: boolean;
  external_ai_consent?: boolean;
  voice_processing_consent?: boolean;
  checkin_enabled?: boolean;
  checkin_preferences?: Record<string, unknown> | null;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface RegisterPayload {
  name: string;
  email: string;
  password: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface SafetyInfo {
  level: string;
  requires_support: boolean;
  recommended_route?: string;
  signals?: string[];
  resources?: Array<{
    title?: string;
    name?: string;
    description?: string;
    contact?: string;
    url?: string;
  }>;
  message?: string;
}

export interface SourceReference {
  document_id?: string | null;
  title?: string;
  source?: string;
  source_url?: string | null;
  category?: string | null;
  excerpt?: string | null;
  snippet?: string;
  score?: number | null;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  emotion?: string | null;
  agents_used?: string[];
  safety?: SafetyInfo;
  recommendations?: Recommendation[];
  sources?: SourceReference[];
  fallback_used?: boolean;
  persisted?: boolean;
  timestamp: string;
}

export interface SessionMessageItem {
  id: string;
  session_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  emotion?: string | null;
  agents_used?: string[];
  safety_level?: string | null;
  source_metadata?: Record<string, unknown>;
  created_at: string;
}

export interface ChatSession {
  id: string;
  title?: string | null;
  created_at: string;
  updated_at?: string;
  message_count?: number;
  messages?: ChatMessage[];
}

export interface SessionListResponse {
  sessions: ChatSession[];
  total: number;
}

export interface SessionDetailResponse {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: SessionMessageItem[];
}

export interface ChatResponse {
  session_id: string;
  message_id: string;
  response: string;
  emotion?: string | null;
  agents_used: string[];
  safety: SafetyInfo;
  recommendations: Recommendation[];
  sources?: SourceReference[];
  fallback_used?: boolean;
  persisted?: boolean;
  service_status?: Record<string, unknown>;
  timestamp: string;
}

export interface VoiceTranscribeResponse {
  text: string;
  language: string;
}

export interface MoodEntry {
  id: string;
  user_id: string;
  score: number;
  emotion: string;
  notes?: string | null;
  sleep_hours?: number | null;
  stress_level?: number | null;
  created_at: string;
}

export interface MoodCreatePayload {
  score: number;
  emotion: string;
  notes?: string;
  sleep_hours?: number | null;
  stress_level?: number | null;
}

export interface MoodSummary {
  total_entries: number;
  average_mood: number | null;
  average_stress: number | null;
  average_sleep_hours: number | null;
  emotion_counts: Record<string, number>;
  latest_entry: MoodEntry | null;
}

export interface JournalEntry {
  id: string;
  user_id: string;
  title: string;
  content: string;
  emotion?: string | null;
  created_at: string;
  updated_at?: string | null;
}

export interface JournalCreatePayload {
  title: string;
  content: string;
  emotion?: string;
}

export interface JournalUpdatePayload {
  title?: string;
  content?: string;
  emotion?: string | null;
}

export interface AssessmentQuestion {
  id?: string | number;
  index?: number;
  text: string;
  options?: Array<{
    value: number;
    label: string;
  }>;
}

export interface AssessmentDefinition {
  assessment_type: 'phq9' | 'gad7' | string;
  title: string;
  description?: string;
  reporting_period?: string;
  questions: Array<string | AssessmentQuestion>;
  options?: Array<{ value: number; label: string }>;
}

export interface AssessmentResult {
  id?: string;
  assessment_type: string;
  score: number;
  severity: string;
  interpretation: string;
  requires_support: boolean;
  safety_resources?: Array<{
    name?: string;
    title?: string;
    contact?: string;
    description?: string;
  }>;
  recommendations: Recommendation[];
  timestamp?: string;
  created_at?: string;
}

export interface BehaviouralInsight {
  id?: string;
  insight_type?: string;
  category?: string;
  title: string;
  description?: string;
  summary?: string;
  supporting_data?: Record<string, unknown>;
  created_at?: string | null;
}

export interface MoodAnalyticsResponse {
  insufficient_data?: boolean;
  message?: string;
  trends?: Array<{
    date: string;
    score?: number;
    stress_level?: number;
    sleep_hours?: number;
  }>;
  emotion_distribution?: Record<string, number>;
  summary?: MoodSummary;
}

export interface BehaviourAnalyticsResponse {
  insufficient_data?: boolean;
  message?: string;
  insights?: BehaviouralInsight[];
  sleep_mood_correlation?: string | null;
  stress_patterns?: Array<Record<string, unknown>>;
  assessment_history?: AssessmentResult[];
  intervention_completion_count?: number;
  data_limitations?: string[];
}

export interface WeeklySummaryResponse {
  insufficient_data?: boolean;
  message?: string;
  summary?: string;
  current_week?: Record<string, number | null>;
  previous_week?: Record<string, number | null>;
  highlights?: string[];
  insights?: BehaviouralInsight[];
}

export interface Recommendation {
  id: string;
  intervention_id?: string | null;
  title: string;
  description: string;
  category: string;
  duration_minutes?: number | null;
  reason?: string;
  helpful?: boolean | null;
}

export interface RecommendationFeedbackPayload {
  helpful: boolean;
  notes?: string;
}

export interface Intervention {
  id: string;
  title: string;
  description: string;
  category: string;
  duration_minutes: number;
  steps?: string[];
  disclaimer?: string;
}

export interface CheckIn {
  id: string;
  notes?: string | null;
  mood_score?: number | null;
  goal_progress?: string | null;
  created_at: string;
}

export interface DashboardResponse {
  user: {
    id?: string;
    name: string;
    preferred_name?: string | null;
  };
  mood_summary: MoodSummary;
  mood_history: MoodEntry[];
  weekly_insights: BehaviouralInsight[];
  recent_journal_entries: Array<{
    id: string;
    title: string;
    emotion?: string | null;
    preview?: string;
    created_at?: string | null;
    updated_at?: string | null;
  }>;
  recent_assessments: Array<{
    id: string;
    assessment_type: string;
    score: number;
    severity: string;
    requires_support: boolean;
    created_at?: string | null;
  }>;
  recommendations: Recommendation[];
  checkin_status: {
    enabled?: boolean;
    completed_today?: boolean;
    last_checkin_at?: string | null;
    journal_analysis_enabled?: boolean;
    onboarding_completed?: boolean;
  };
}
