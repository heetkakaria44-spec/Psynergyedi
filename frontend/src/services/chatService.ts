import { apiRequest } from './apiClient';
import type {
  ChatMessage,
  ChatResponse,
  ChatSession,
  SessionDetailResponse,
  SessionListResponse,
  SourceReference,
  VoiceTranscribeResponse,
} from '../types';

export const chatService = {
  sendMessage(message: string, sessionId: string | null): Promise<ChatResponse> {
    return apiRequest<ChatResponse>('/chat/message', {
      method: 'POST',
      body: { message, session_id: sessionId },
    });
  },

  async listSessions(signal?: AbortSignal): Promise<ChatSession[]> {
    const data = await apiRequest<SessionListResponse | ChatSession[]>('/chat/sessions', {
      signal,
    });
    if (Array.isArray(data)) {
      return data;
    }
    return Array.isArray(data?.sessions) ? data.sessions : [];
  },

  async getSession(sessionId: string, signal?: AbortSignal): Promise<ChatSession> {
    const detail = await apiRequest<SessionDetailResponse>(`/chat/sessions/${sessionId}`, {
      signal,
    });
    const messages: ChatMessage[] = (detail.messages || []).map((item) => {
      const metadata = item.source_metadata || {};
      const rawSources = Array.isArray(metadata.sources)
        ? (metadata.sources as SourceReference[])
        : [];
      const safetyLevel = item.safety_level || undefined;
      return {
        id: item.id,
        role: item.role,
        content: item.content,
        emotion: item.emotion,
        agents_used: item.agents_used || [],
        safety: safetyLevel
          ? {
              level: safetyLevel,
              requires_support: safetyLevel === 'high' || safetyLevel === 'urgent',
            }
          : undefined,
        sources: rawSources,
        persisted: true,
        timestamp: item.created_at,
      };
    });

    return {
      id: detail.id,
      title: detail.title,
      created_at: detail.created_at,
      updated_at: detail.updated_at,
      messages,
    };
  },

  deleteSession(sessionId: string): Promise<void> {
    return apiRequest<void>(`/chat/sessions/${sessionId}`, { method: 'DELETE' });
  },

  transcribeVoice(audioBlob: Blob, filename = 'recording.webm'): Promise<VoiceTranscribeResponse> {
    const formData = new FormData();
    formData.append('file', audioBlob, filename);
    return apiRequest<VoiceTranscribeResponse>('/voice/transcribe', {
      method: 'POST',
      body: formData,
      isMultipart: true,
    });
  },
};
