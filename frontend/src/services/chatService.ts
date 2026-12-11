import { apiRequest } from './apiClient';
import type { ChatResponse, ChatSession, VoiceTranscribeResponse } from '../types';

export const chatService = {
  sendMessage(message: string, sessionId: string | null): Promise<ChatResponse> {
    return apiRequest<ChatResponse>('/chat/message', {
      method: 'POST',
      body: { message, session_id: sessionId },
    });
  },

  listSessions(signal?: AbortSignal): Promise<ChatSession[]> {
    return apiRequest<ChatSession[]>('/chat/sessions', { signal });
  },

  getSession(sessionId: string, signal?: AbortSignal): Promise<ChatSession> {
    return apiRequest<ChatSession>(`/chat/sessions/${sessionId}`, { signal });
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
