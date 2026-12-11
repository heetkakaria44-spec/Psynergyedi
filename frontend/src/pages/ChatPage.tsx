import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Bot,
  ChevronDown,
  ChevronUp,
  Loader2,
  Mic,
  Plus,
  RefreshCw,
  Send,
  ShieldAlert,
  Square,
  Trash2,
  Volume2,
  VolumeX,
  X,
} from 'lucide-react';
import { EmptyState, ErrorBanner } from '../components/common/StateViews';
import { AppLayout } from '../components/layout/AppLayout';
import { useAuth } from '../context/AuthContext';
import { useVoiceRecorder } from '../hooks/useVoiceRecorder';
import { ApiError } from '../services/apiClient';
import { chatService } from '../services/chatService';
import type { ChatMessage, ChatSession } from '../types';
import {
  formatDateTime,
  formatDurationSeconds,
  getAgentMetadata,
} from '../utils/formatters';

export const ChatPage: React.FC = () => {
  const { user } = useAuth();
  const voiceConsent = user?.preferences?.voice_processing_consent;

  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [activeSessionPersisted, setActiveSessionPersisted] = useState<boolean>(true);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loadingSessions, setLoadingSessions] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);

  const [inputText, setInputText] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFailedMessage, setLastFailedMessage] = useState<string | null>(null);
  const [expandedDetails, setExpandedDetails] = useState<Record<string, boolean>>({});
  const [transcribing, setTranscribing] = useState(false);
  const [speakingMessageId, setSpeakingMessageId] = useState<string | null>(null);

  const {
    isSupported: micSupported,
    isRecording,
    elapsedSeconds,
    error: micError,
    startRecording,
    stopRecording,
    cancelRecording,
    clearError: clearMicError,
  } = useVoiceRecorder();

  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, sending, scrollToBottom]);

  useEffect(() => {
    return () => {
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  const loadSessions = useCallback(async (signal?: AbortSignal) => {
    setLoadingSessions(true);
    try {
      const list = await chatService.listSessions(signal);
      setSessions(list);
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      // Sessions endpoint may fail if backend core isn't running yet; surface clearly.
      setError(
        err instanceof ApiError
          ? err.detail
          : 'Unable to load conversation sessions from the server.',
      );
    } finally {
      setLoadingSessions(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    loadSessions(controller.signal);
    return () => controller.abort();
  }, [loadSessions]);

  const handleSelectSession = async (sessionId: string) => {
    setActiveSessionId(sessionId);
    setActiveSessionPersisted(true);
    setLoadingMessages(true);
    setError(null);
    try {
      const detail = await chatService.getSession(sessionId);
      setMessages(detail.messages || []);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to load conversation history.');
    } finally {
      setLoadingMessages(false);
    }
  };

  const handleNewConversation = () => {
    setActiveSessionId(null);
    setActiveSessionPersisted(true);
    setMessages([]);
    setError(null);
    setLastFailedMessage(null);
  };

  const handleDeleteSession = async (sessionId: string) => {
    try {
      await chatService.deleteSession(sessionId);
      setSessions((prev) => prev.filter((item) => item.id !== sessionId));
      if (activeSessionId === sessionId) {
        handleNewConversation();
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to delete conversation.');
    }
  };

  const sendPrompt = async (textToSend: string) => {
    const trimmed = textToSend.trim();
    if (!trimmed || sending) return;

    setError(null);
    setLastFailedMessage(null);

    const optimisticUserMsg: ChatMessage = {
      id: `local-${Date.now()}`,
      role: 'user',
      content: trimmed,
      timestamp: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);
    setInputText('');
    setSending(true);

    try {
      const reply = await chatService.sendMessage(trimmed, activeSessionId);
      const isPersisted = reply.persisted !== false;
      setActiveSessionPersisted(isPersisted);
      setActiveSessionId(isPersisted ? reply.session_id : null);

      const assistantMsg: ChatMessage = {
        id: reply.message_id,
        role: 'assistant',
        content: reply.response,
        emotion: reply.emotion,
        agents_used: reply.agents_used || [],
        safety: reply.safety,
        recommendations: reply.recommendations || [],
        sources: reply.sources || [],
        fallback_used: Boolean(reply.fallback_used),
        persisted: isPersisted,
        timestamp: reply.timestamp || new Date().toISOString(),
      };
      setMessages((prev) => [...prev, assistantMsg]);
      if (isPersisted) {
        loadSessions();
      }
    } catch (err) {
      setLastFailedMessage(trimmed);
      setError(
        err instanceof ApiError
          ? err.detail
          : 'Failed to receive a response from the AI orchestration service.',
      );
    } finally {
      setSending(false);
    }
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      sendPrompt(inputText);
    }
  };

  const handleStopAndTranscribe = async () => {
    const blob = await stopRecording();
    if (!blob) return;

    setTranscribing(true);
    setError(null);
    try {
      const result = await chatService.transcribeVoice(blob);
      setInputText((prev) => (prev ? `${prev} ${result.text}` : result.text));
    } catch (err) {
      setError(
        err instanceof ApiError
          ? `${err.detail} You can still type your message below.`
          : 'Voice transcription failed. You can continue using text input.',
      );
    } finally {
      setTranscribing(false);
    }
  };

  const toggleSpeak = (message: ChatMessage) => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    if (speakingMessageId === message.id) {
      window.speechSynthesis.cancel();
      setSpeakingMessageId(null);
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(message.content);
    utterance.onend = () => setSpeakingMessageId(null);
    utterance.onerror = () => setSpeakingMessageId(null);
    setSpeakingMessageId(message.id);
    window.speechSynthesis.speak(utterance);
  };

  const toggleDetails = (msgId: string) => {
    setExpandedDetails((prev) => ({ ...prev, [msgId]: !prev[msgId] }));
  };

  return (
    <AppLayout
      title="AI Support Chat"
      subtitle="Connected to the central LangGraph seven-agent workflow"
      actions={
        <button type="button" onClick={handleNewConversation} className="btn-secondary">
          <Plus className="h-4 w-4" />
          <span>New Conversation</span>
        </button>
      }
    >
      <div className="grid gap-5 lg:grid-cols-12">
        {/* Conversation History Sidebar */}
        <aside className="wellness-card flex flex-col p-4 lg:col-span-4 xl:col-span-3">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold text-navy-900">Conversations</h2>
            <button
              type="button"
              onClick={handleNewConversation}
              className="rounded-lg bg-teal-50 px-2.5 py-1 text-xs font-semibold text-teal-700 hover:bg-teal-100"
            >
              + New
            </button>
          </div>

          {loadingSessions ? (
            <div className="py-8 text-center text-xs text-slate-400">Loading sessions...</div>
          ) : sessions.length === 0 ? (
            <p className="rounded-xl bg-slate-50 p-4 text-xs text-slate-500">
              No saved conversations yet. Send a message to begin.
            </p>
          ) : (
            <div className="max-h-[420px] space-y-1.5 overflow-y-auto pr-1">
              {sessions.map((session) => {
                const isActive = session.id === activeSessionId;
                return (
                  <div
                    key={session.id}
                    className={`group flex items-center justify-between gap-2 rounded-xl px-3 py-2.5 text-xs transition-colors ${
                      isActive
                        ? 'bg-teal-50 text-teal-800'
                        : 'text-slate-700 hover:bg-slate-100/80'
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => handleSelectSession(session.id)}
                      className="min-w-0 flex-1 text-left"
                    >
                      <p className="truncate font-semibold">
                        {session.title || 'Wellness Session'}
                      </p>
                      <p className="text-[11px] text-slate-400">
                        {formatDateTime(session.updated_at || session.created_at)}
                      </p>
                    </button>
                    <button
                      type="button"
                      aria-label="Delete conversation"
                      onClick={() => handleDeleteSession(session.id)}
                      className="rounded-md p-1 text-slate-400 opacity-70 hover:bg-rose-50 hover:text-rose-600 group-hover:opacity-100"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </aside>

        {/* Chat Thread & Input */}
        <section className="wellness-card flex min-h-[560px] flex-col p-0 lg:col-span-8 xl:col-span-9">
          {!activeSessionPersisted && (
            <div className="border-b border-lavender-200 bg-lavender-50 px-5 py-2.5 text-xs text-navy-800">
              <span className="font-semibold">Temporary conversation:</span> Conversation memory is
              currently disabled in your privacy settings, so this exchange is visible only in this
              session and will not be saved to history.
            </div>
          )}
          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            {loadingMessages ? (
              <div className="flex h-full items-center justify-center py-12 text-sm text-slate-500">
                <Loader2 className="mr-2 h-4 w-4 animate-spin text-teal-600" />
                Loading messages...
              </div>
            ) : messages.length === 0 ? (
              <EmptyState
                icon={<Bot className="h-5 w-5" />}
                title="Start a supportive conversation"
                description="Share how you're feeling or ask for a grounding exercise. Every message passes through safety checks and transparently shows which agents participated."
              />
            ) : (
              messages.map((msg) => {
                const isUser = msg.role === 'user';
                const detailsOpen = Boolean(expandedDetails[msg.id]);

                return (
                  <div
                    key={msg.id}
                    className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}
                  >
                    <div
                      className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-xs sm:max-w-[75%] ${
                        isUser
                          ? 'bg-navy-900 text-white'
                          : 'border border-slate-200/80 bg-slate-50 text-navy-900'
                      }`}
                    >
                      <p className="whitespace-pre-wrap">{msg.content}</p>

                      <div
                        className={`mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] ${
                          isUser ? 'text-slate-300' : 'text-slate-400'
                        }`}
                      >
                        <span>{formatDateTime(msg.timestamp)}</span>
                        {!isUser && typeof window !== 'undefined' && 'speechSynthesis' in window && (
                          <button
                            type="button"
                            onClick={() => toggleSpeak(msg)}
                            className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-slate-500 hover:bg-slate-200/60 hover:text-navy-900"
                          >
                            {speakingMessageId === msg.id ? (
                              <>
                                <VolumeX className="h-3.5 w-3.5" />
                                <span>Stop audio</span>
                              </>
                            ) : (
                              <>
                                <Volume2 className="h-3.5 w-3.5" />
                                <span>Listen</span>
                              </>
                            )}
                          </button>
                        )}
                      </div>
                    </div>

                    {/* Supportive Safety Banner (non-alarming, uses backend-provided resources) */}
                    {!isUser && msg.safety?.requires_support && (
                      <div className="mt-2 max-w-[85%] rounded-xl border border-lavender-200 bg-lavender-50 p-4 text-xs text-navy-900 sm:max-w-[75%]">
                        <div className="flex items-start gap-2.5">
                          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-lavender-600" />
                          <div className="space-y-2">
                            <p className="font-semibold">Supportive Resources Available</p>
                            <p className="leading-relaxed text-slate-700">
                              {msg.safety.message ||
                                'If you are experiencing intense distress, reaching out to a trusted person or qualified professional can help.'}
                            </p>
                            {msg.safety.resources && msg.safety.resources.length > 0 && (
                              <ul className="space-y-1.5 border-t border-lavender-200/80 pt-2">
                                {msg.safety.resources.map((res, idx) => (
                                  <li key={idx} className="text-navy-800">
                                    <span className="font-semibold">
                                      {res.name || res.title || 'Support Resource'}
                                    </span>
                                    {res.contact && <span> — {res.contact}</span>}
                                    {res.description && (
                                      <span className="block text-slate-600">
                                        {res.description}
                                      </span>
                                    )}
                                  </li>
                                ))}
                              </ul>
                            )}
                          </div>
                        </div>
                      </div>
                    )}

                    {/* Suggested Activities from Backend */}
                    {!isUser && msg.recommendations && msg.recommendations.length > 0 && (
                      <div className="mt-2 flex max-w-[85%] flex-wrap gap-2 sm:max-w-[75%]">
                        {msg.recommendations.map((rec) => (
                          <div
                            key={rec.id}
                            className="rounded-xl border border-teal-200 bg-teal-50/60 px-3 py-2 text-xs text-navy-900"
                          >
                            <p className="font-semibold text-teal-800">{rec.title}</p>
                            <p className="text-slate-600">{rec.description}</p>
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Genuine AI Processing Details */}
                    {!isUser && msg.agents_used && msg.agents_used.length > 0 && (
                      <div className="mt-1.5 max-w-[85%] sm:max-w-[75%]">
                        <button
                          type="button"
                          onClick={() => toggleDetails(msg.id)}
                          className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-navy-900"
                        >
                          <span>AI Processing Details ({msg.agents_used.length} agents)</span>
                          {detailsOpen ? (
                            <ChevronUp className="h-3.5 w-3.5" />
                          ) : (
                            <ChevronDown className="h-3.5 w-3.5" />
                          )}
                        </button>

                        {detailsOpen && (
                          <div className="mt-2 space-y-2 rounded-xl border border-slate-200 bg-white p-3 text-xs">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <p className="font-semibold text-navy-800">Executed Agents</p>
                              {msg.fallback_used && (
                                <span className="rounded-md bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800 ring-1 ring-amber-200">
                                  Limited-support fallback
                                </span>
                              )}
                            </div>
                            <ul className="space-y-1">
                              {msg.agents_used.map((agentId) => {
                                const meta = getAgentMetadata(agentId);
                                return (
                                  <li key={agentId} className="text-slate-600">
                                    <span className="font-semibold text-navy-900">
                                      {meta.label}
                                    </span>{' '}
                                    — {meta.responsibility}
                                  </li>
                                );
                              })}
                            </ul>

                            {msg.sources && msg.sources.length > 0 && (
                              <div className="border-t border-slate-100 pt-2">
                                <p className="font-semibold text-navy-800">Knowledge References</p>
                                <ul className="mt-1 space-y-1">
                                  {msg.sources.map((src, idx) => (
                                    <li key={idx} className="text-slate-600">
                                      {src.title || src.source || 'Wellness Resource'}
                                      {src.category ? ` (${src.category})` : ''}
                                    </li>
                                  ))}
                                </ul>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })
            )}

            {sending && (
              <div className="flex items-center gap-2 text-xs text-slate-500">
                <Loader2 className="h-4 w-4 animate-spin text-teal-600" />
                <span>Coordinating wellness agents...</span>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Errors & Voice Notices */}
          <div className="space-y-2 border-t border-slate-100 px-5 pt-3">
            {error && (
              <ErrorBanner
                message={error}
                onRetry={lastFailedMessage ? () => sendPrompt(lastFailedMessage) : undefined}
              />
            )}
            {micError && (
              <div className="flex items-center justify-between rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs text-amber-800">
                <span>{micError}</span>
                <button type="button" onClick={clearMicError} className="ml-2 font-semibold">
                  Dismiss
                </button>
              </div>
            )}
          </div>

          {/* Input & Voice Controls */}
          <div className="p-4">
            {isRecording && (
              <div className="mb-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-teal-200 bg-teal-50 px-4 py-2.5 text-xs text-teal-900">
                <div className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-rose-500" />
                  <span className="font-semibold">
                    Recording audio... {formatDurationSeconds(elapsedSeconds)}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={cancelRecording}
                    className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 font-semibold text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50"
                  >
                    <X className="h-3.5 w-3.5" />
                    <span>Cancel</span>
                  </button>
                  <button
                    type="button"
                    onClick={handleStopAndTranscribe}
                    className="inline-flex items-center gap-1 rounded-lg bg-teal-600 px-2.5 py-1 font-semibold text-white hover:bg-teal-700"
                  >
                    <Square className="h-3 w-3" />
                    <span>Stop &amp; Transcribe</span>
                  </button>
                </div>
              </div>
            )}

            {transcribing && (
              <div className="mb-2 flex items-center gap-2 text-xs text-teal-700">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                <span>Transcribing audio via Voice Interaction Agent...</span>
              </div>
            )}

            <div className="flex items-end gap-2">
              <button
                type="button"
                aria-label={isRecording ? 'Recording active' : 'Record voice message'}
                disabled={!micSupported || isRecording || transcribing || voiceConsent === false}
                title={
                  voiceConsent === false
                    ? 'Enable voice processing consent in Settings to record audio'
                    : 'Record voice message'
                }
                onClick={startRecording}
                className="btn-secondary shrink-0 px-3 py-2.5"
              >
                <Mic className="h-4 w-4 text-teal-600" />
              </button>

              <textarea
                rows={2}
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Share what's on your mind... (Enter to send, Shift+Enter for newline)"
                className="input-field min-h-[44px] flex-1 resize-none"
              />

              {lastFailedMessage && !sending && (
                <button
                  type="button"
                  onClick={() => sendPrompt(lastFailedMessage)}
                  className="btn-secondary shrink-0 px-3 py-2.5"
                  aria-label="Retry last message"
                >
                  <RefreshCw className="h-4 w-4" />
                </button>
              )}

              <button
                type="button"
                disabled={sending || !inputText.trim()}
                onClick={() => sendPrompt(inputText)}
                className="btn-primary shrink-0 px-4 py-2.5"
              >
                <Send className="h-4 w-4" />
                <span className="hidden sm:inline">Send</span>
              </button>
            </div>
            {voiceConsent === false && (
              <p className="mt-2 text-[11px] text-slate-400">
                Voice recording is disabled by your privacy preferences. You can enable it in
                Settings anytime.
              </p>
            )}
          </div>
        </section>
      </div>
    </AppLayout>
  );
};
