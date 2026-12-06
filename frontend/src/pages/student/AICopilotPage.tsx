import { useCallback, useEffect, useRef, useState } from "react";
import {
  Archive,
  Bookmark,
  BookOpen,
  Bot,
  Brain,
  Check,
  Copy,
  Download,
  FileText,
  GitBranch,
  HelpCircle,
  Loader2,
  PanelRightClose,
  PanelRightOpen,
  Paperclip,
  Pin,
  Plus,
  RefreshCw,
  Search,
  Send,
  Square,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  X,
} from "lucide-react";
import { SafeMarkdownHtml } from "../../components/common/SafeMarkdownHtml";
import { apiClient } from "../../lib/api-client";

interface SourceRef {
  id?: string;
  source_title: string;
  source_url?: string | null;
  source_page_number?: number | null;
  supporting_passage?: string | null;
  source_authority?: string | null;
  relevance_score?: number | null;
}

interface ChatMessage {
  id: string;
  role: string;
  content: string;
  message_status?: string;
  model_name?: string | null;
  follow_up_suggestions?: string[];
  sources?: SourceRef[];
}

interface ConversationSummary {
  id: string;
  title: string;
  preferred_language: string;
  selected_mode: string;
  is_pinned: boolean;
  is_archived: boolean;
  updated_at: string;
}

interface MemoryItem {
  id: string;
  memory_type: string;
  memory_value: string;
  is_enabled: boolean;
}

export function AICopilotPage() {
  const [modes, setModes] = useState<Array<{ id: string; description: string }>>([]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [usage, setUsage] = useState<{
    requests_today: number;
    daily_request_limit: number;
    tokens_today: number;
    daily_token_limit: number;
  } | null>(null);

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [showArchived, setShowArchived] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [activeTitle, setActiveTitle] = useState("New Conversation");
  const [messages, setMessages] = useState<ChatMessage[]>([]);

  const [selectedMode, setSelectedMode] = useState("AUTO");
  const [language, setLanguage] = useState("en");
  const [composer, setComposer] = useState("");
  const [attachments, setAttachments] = useState<
    Array<{ id: string; original_filename: string; file_size: number }>
  >([]);
  const [uploading, setUploading] = useState(false);

  const [isStreaming, setIsStreaming] = useState(false);
  const [activityLabel, setActivityLabel] = useState("");
  const [activeRequestId, setActiveRequestId] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const [rightPanelOpen, setRightPanelOpen] = useState(true);
  const [activeSources, setActiveSources] = useState<SourceRef[]>([]);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [statusToast, setStatusToast] = useState<string | null>(null);

  // Memory modal state
  const [memoryOpen, setMemoryOpen] = useState(false);
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [newMemoryType, setNewMemoryType] = useState("STUDY_GOAL");
  const [newMemoryValue, setNewMemoryValue] = useState("");

  // Interactive Quiz modal/panel
  const [quizState, setQuizState] = useState<{
    quiz_id: string;
    total_questions: number;
    current_question: {
      index: number;
      source: string;
      question_text: string;
      options: Array<{ label: string; text: string }>;
    } | null;
    feedback?: string;
    score?: number;
    completed?: boolean;
  } | null>(null);

  const [copiedId, setCopiedId] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadSidebar = useCallback(async () => {
    try {
      const [convs, modesRes, sugRes, usageRes] = await Promise.all([
        apiClient.copilotListConversations({ search: searchQuery || undefined, archived: showArchived }),
        apiClient.copilotGetModes(),
        apiClient.copilotGetSuggestions(),
        apiClient.copilotGetUsage(),
      ]);
      setConversations(convs);
      setModes(modesRes.modes);
      setSuggestions(sugRes.suggestions);
      setUsage(usageRes);
    } catch {
      // ignore initial sidebar errors
    }
  }, [searchQuery, showArchived]);

  useEffect(() => {
    void loadSidebar();
  }, [loadSidebar]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isStreaming]);

  const showToast = (msg: string) => {
    setStatusToast(msg);
    setTimeout(() => setStatusToast(null), 2600);
  };

  const openConversation = async (convId: string) => {
    setErrorBanner(null);
    try {
      const data = await apiClient.copilotGetConversation(convId);
      setActiveConvId(data.id);
      setActiveTitle(data.title);
      setSelectedMode(data.selected_mode || "AUTO");
      setLanguage(data.preferred_language || "en");
      setMessages(data.messages);
      const lastWithSources = [...data.messages].reverse().find((m) => (m.sources?.length ?? 0) > 0);
      setActiveSources(lastWithSources?.sources ?? []);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to load conversation.");
    }
  };

  const startNewConversation = () => {
    setActiveConvId(null);
    setActiveTitle("New Conversation");
    setMessages([]);
    setActiveSources([]);
    setAttachments([]);
    setQuizState(null);
    setErrorBanner(null);
  };

  const handleSend = async (overridePrompt?: string) => {
    const promptText = (overridePrompt ?? composer).trim();
    if (!promptText || isStreaming) return;
    setErrorBanner(null);
    if (!overridePrompt) setComposer("");

    const tempUserId = `tmp-u-${Date.now()}`;
    const tempAsstId = `tmp-a-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      { id: tempUserId, role: "user", content: promptText },
      { id: tempAsstId, role: "assistant", content: "", sources: [] },
    ]);

    setIsStreaming(true);
    setActivityLabel("Connecting to TNPSC Copilot...");
    const controller = new AbortController();
    abortRef.current = controller;

    let resolvedConvId = activeConvId;
    const streamedCitations: SourceRef[] = [];

    try {
      await apiClient.copilotStreamChat(
        {
          message: promptText,
          conversation_id: activeConvId,
          selected_mode: selectedMode,
          preferred_language: language,
          attachment_ids: attachments.map((a) => a.id),
        },
        (ev) => {
          const evType = String(ev.type || "");
          if (evType === "started") {
            setActiveRequestId(String(ev.request_id || ""));
            resolvedConvId = String(ev.conversation_id || resolvedConvId || "");
            if (resolvedConvId) setActiveConvId(resolvedConvId);
            if (ev.conversation_title) setActiveTitle(String(ev.conversation_title));
          } else if (evType === "retrieving" || evType === "generating") {
            setActivityLabel(String(ev.activity || "Preparing response..."));
          } else if (evType === "citation") {
            const src: SourceRef = {
              source_title: String(ev.source_title || ""),
              source_url: (ev.source_url as string) || null,
              source_page_number: (ev.source_page_number as number) || null,
              supporting_passage: (ev.supporting_passage as string) || null,
              source_authority: (ev.source_authority as string) || null,
              relevance_score: (ev.relevance_score as number) || null,
            };
            streamedCitations.push(src);
            setActiveSources([...streamedCitations]);
          } else if (evType === "text_delta") {
            const delta = String(ev.delta || "");
            setMessages((prev) =>
              prev.map((m) => (m.id === tempAsstId ? { ...m, content: m.content + delta } : m))
            );
          } else if (evType === "completed") {
            const msgId = String(ev.message_id || tempAsstId);
            const followUps = (ev.follow_up_suggestions as string[]) || [];
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAsstId
                  ? {
                      ...m,
                      id: msgId,
                      follow_up_suggestions: followUps,
                      sources: [...streamedCitations],
                    }
                  : m
              )
            );
          } else if (evType === "error") {
            setErrorBanner(String(ev.detail || "AI request failed."));
          }
        },
        controller.signal
      );
      setAttachments([]);
      await loadSidebar();
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setErrorBanner(err instanceof Error ? err.message : "Failed to stream response.");
      }
    } finally {
      setIsStreaming(false);
      setActivityLabel("");
      setActiveRequestId(null);
      abortRef.current = null;
    }
  };

  const handleStop = async () => {
    if (activeRequestId) {
      await apiClient.copilotCancelRequest(activeRequestId).catch(() => {});
    }
    abortRef.current?.abort();
    setIsStreaming(false);
  };

  const handleFileUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploading(true);
    setErrorBanner(null);
    try {
      const uploaded = await apiClient.copilotUploadAttachment(files[0], activeConvId);
      setAttachments((prev) => [...prev, uploaded]);
      showToast(`Attached ${uploaded.original_filename}`);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Attachment upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleRegenerate = async (messageId: string) => {
    if (isStreaming) return;
    setErrorBanner(null);
    try {
      const res = (await apiClient.copilotRegenerateMessage(messageId)) as {
        assistant_message: ChatMessage;
      };
      setMessages((prev) => [...prev, res.assistant_message]);
      showToast("Generated alternative response");
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Regenerate failed.");
    }
  };

  const handleBranch = async (messageId: string) => {
    try {
      const branch = await apiClient.copilotBranchMessage(messageId);
      await loadSidebar();
      await openConversation(branch.id);
      showToast("Branched conversation");
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Branch failed.");
    }
  };

  const handleExport = async (convId: string) => {
    try {
      const data = await apiClient.copilotExportConversation(convId);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `copilot-conversation-${convId.slice(0, 8)}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setErrorBanner("Failed to export conversation.");
    }
  };

  const openMemoryModal = async () => {
    setMemoryOpen(true);
    try {
      setMemories(await apiClient.copilotListMemory());
    } catch {
      // ignore
    }
  };

  const handleStartQuiz = async () => {
    setErrorBanner(null);
    try {
      const qz = await apiClient.copilotStartQuiz({ language, total_questions: 5 });
      setQuizState({
        quiz_id: qz.quiz_id,
        total_questions: qz.total_questions,
        current_question: qz.current_question,
        score: 0,
      });
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Could not start interactive quiz.");
    }
  };

  const handleAnswerQuiz = async (label: string, requestHint = false) => {
    if (!quizState) return;
    try {
      const res = (await apiClient.copilotAnswerQuiz(quizState.quiz_id, {
        user_answer: label,
        request_hint: requestHint,
      })) as Record<string, unknown>;
      if (res.status === "HINT") {
        setQuizState((prev) => (prev ? { ...prev, feedback: String(res.hint || "") } : null));
        return;
      }
      const nextQ = res.next_question as typeof quizState.current_question;
      setQuizState({
        quiz_id: quizState.quiz_id,
        total_questions: Number(res.total_questions || quizState.total_questions),
        current_question: nextQ,
        feedback: `${res.evaluation_status}: ${res.explanation || ""}`,
        score: Number(res.practice_score || 0),
        completed: res.status === "COMPLETED",
      });
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Quiz submission failed.");
    }
  };

  return (
    <div className="flex h-[calc(100vh-5rem)] overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-950">
      {/* Left Sidebar: Conversations & Memory */}
      <aside className="hidden w-72 flex-shrink-0 flex-col border-r border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-900/60 md:flex">
        <div className="flex items-center justify-between gap-2 border-b border-slate-200 p-3 dark:border-slate-800">
          <button
            onClick={startNewConversation}
            className="flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-medium text-white hover:bg-indigo-700"
          >
            <Plus className="h-3.5 w-3.5" />
            New Conversation
          </button>
          <button
            onClick={openMemoryModal}
            title="Learning Memory Preferences"
            className="rounded-lg border border-slate-300 bg-white p-2 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            <Brain className="h-4 w-4" />
          </button>
        </div>

        <div className="p-2.5">
          <div className="relative">
            <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search conversations..."
              className="w-full rounded-md border border-slate-200 bg-white py-1.5 pl-8 pr-2 text-xs text-slate-800 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
            />
          </div>
          <div className="mt-2 flex gap-1 text-[11px]">
            <button
              onClick={() => setShowArchived(false)}
              className={`flex-1 rounded py-1 font-medium ${!showArchived ? "bg-slate-900 text-white dark:bg-indigo-600" : "text-slate-600 hover:bg-slate-200 dark:text-slate-300"}`}
            >
              Recent
            </button>
            <button
              onClick={() => setShowArchived(true)}
              className={`flex-1 rounded py-1 font-medium ${showArchived ? "bg-slate-900 text-white dark:bg-indigo-600" : "text-slate-600 hover:bg-slate-200 dark:text-slate-300"}`}
            >
              Archived
            </button>
          </div>
        </div>

        <div className="flex-1 space-y-1 overflow-y-auto px-2 pb-3">
          {conversations.length === 0 ? (
            <p className="px-2 py-6 text-center text-xs text-slate-500">
              No {showArchived ? "archived " : ""}conversations yet.
            </p>
          ) : (
            conversations.map((c) => (
              <div
                key={c.id}
                onClick={() => void openConversation(c.id)}
                className={`group flex cursor-pointer items-center justify-between rounded-lg px-2.5 py-2 text-xs ${
                  activeConvId === c.id
                    ? "bg-indigo-50 font-medium text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
                    : "text-slate-700 hover:bg-slate-200/60 dark:text-slate-300 dark:hover:bg-slate-800"
                }`}
              >
                <div className="flex min-w-0 items-center gap-1.5">
                  {c.is_pinned && <Pin className="h-3 w-3 flex-shrink-0 text-indigo-600" />}
                  <span className="truncate">{c.title}</span>
                </div>
                <div className="hidden items-center gap-1 group-hover:flex" onClick={(e) => e.stopPropagation()}>
                  <button
                    title="Pin"
                    onClick={() =>
                      void apiClient
                        .copilotUpdateConversation(c.id, { is_pinned: !c.is_pinned })
                        .then(loadSidebar)
                    }
                    className="rounded p-1 hover:bg-slate-300/60"
                  >
                    <Pin className="h-3 w-3" />
                  </button>
                  <button
                    title={c.is_archived ? "Restore" : "Archive"}
                    onClick={() =>
                      void apiClient
                        .copilotUpdateConversation(c.id, { is_archived: !c.is_archived })
                        .then(loadSidebar)
                    }
                    className="rounded p-1 hover:bg-slate-300/60"
                  >
                    <Archive className="h-3 w-3" />
                  </button>
                  <button
                    title="Delete"
                    onClick={() =>
                      void apiClient.copilotDeleteConversation(c.id).then(() => {
                        if (activeConvId === c.id) startNewConversation();
                        void loadSidebar();
                      })
                    }
                    className="rounded p-1 text-red-600 hover:bg-red-100"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </aside>

      {/* Main Conversation Panel */}
      <main className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-4 py-2.5 dark:border-slate-800">
          <div className="flex items-center gap-2 min-w-0">
            <Bot className="h-5 w-5 text-indigo-600 flex-shrink-0" />
            <h1 className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">
              {activeTitle}
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="AI Mode"
              value={selectedMode}
              onChange={(e) => setSelectedMode(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-800 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
            >
              {(modes.length > 0
                ? modes
                : [
                    { id: "AUTO", description: "Auto" },
                    { id: "GENERAL_ASSISTANT", description: "General" },
                    { id: "TNPSC_TUTOR", description: "TNPSC Tutor" },
                    { id: "EXPLAIN_SIMPLY", description: "Explain Simply" },
                    { id: "DEEP_LEARNING", description: "Deep Learning" },
                    { id: "MATHEMATICS_TUTOR", description: "Math Tutor" },
                    { id: "QUICK_REVISION", description: "Quick Revision" },
                    { id: "QUIZ_MODE", description: "Quiz Mode" },
                    { id: "DOCUMENT_ASSISTANT", description: "Document Assistant" },
                    { id: "EXAM_REVIEW", description: "Exam Review" },
                  ]
              ).map((m) => (
                <option key={m.id} value={m.id}>
                  {m.id.replace(/_/g, " ")}
                </option>
              ))}
            </select>

            <select
              aria-label="Response Language"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs text-slate-800 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
            >
              <option value="en">English</option>
              <option value="ta">தமிழ் (Tamil)</option>
              <option value="both">Bilingual (EN + TA)</option>
            </select>

            <button
              onClick={handleStartQuiz}
              className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100 dark:border-indigo-900 dark:bg-indigo-950 dark:text-indigo-300"
            >
              <HelpCircle className="h-3.5 w-3.5" />
              Interactive Quiz
            </button>

            {activeConvId && (
              <button
                onClick={() => void handleExport(activeConvId)}
                title="Export conversation JSON"
                className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300"
              >
                <Download className="h-3.5 w-3.5" />
              </button>
            )}

            {usage && (
              <span className="hidden rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300 lg:inline-block">
                {usage.requests_today}/{usage.daily_request_limit} reqs today
              </span>
            )}

            <button
              onClick={() => setRightPanelOpen((v) => !v)}
              title="Toggle Sources Panel"
              className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300"
            >
              {rightPanelOpen ? (
                <PanelRightClose className="h-4 w-4" />
              ) : (
                <PanelRightOpen className="h-4 w-4" />
              )}
            </button>
          </div>
        </header>

        {errorBanner && (
          <div className="mx-4 mt-3 flex items-center justify-between rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
            <span>{errorBanner}</span>
            <button onClick={() => setErrorBanner(null)}>
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {statusToast && (
          <div className="mx-4 mt-2 rounded-md bg-emerald-50 px-3 py-1.5 text-xs font-medium text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300">
            {statusToast}
          </div>
        )}

        {/* Messages / Welcome / Quiz */}
        <div className="flex-1 overflow-y-auto px-4 py-5">
          {quizState && (
            <div className="mx-auto mb-5 max-w-3xl rounded-xl border border-indigo-200 bg-indigo-50/40 p-4 dark:border-indigo-900 dark:bg-indigo-950/20">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-indigo-700 dark:text-indigo-300">
                  Interactive Practice Quiz (Separate from Official Rankings)
                </span>
                <button
                  onClick={() => setQuizState(null)}
                  className="text-xs text-slate-500 hover:text-slate-700"
                >
                  Close
                </button>
              </div>
              {quizState.feedback && (
                <p className="mt-2 rounded bg-white p-2 text-xs text-slate-700 dark:bg-slate-900 dark:text-slate-200">
                  {quizState.feedback}
                </p>
              )}
              {quizState.completed || !quizState.current_question ? (
                <div className="mt-3 text-sm font-semibold text-emerald-700 dark:text-emerald-300">
                  Quiz Completed! Practice Score: {quizState.score ?? 0} / {quizState.total_questions}
                </div>
              ) : (
                <div className="mt-3">
                  <p className="text-xs text-slate-500">
                    Question {quizState.current_question.index + 1} of {quizState.total_questions} •{" "}
                    {quizState.current_question.source}
                  </p>
                  <p className="mt-1 text-sm font-medium text-slate-900 dark:text-slate-100">
                    {quizState.current_question.question_text}
                  </p>
                  <div className="mt-3 grid gap-2 sm:grid-cols-2">
                    {quizState.current_question.options.map((opt) => (
                      <button
                        key={opt.label}
                        onClick={() => void handleAnswerQuiz(opt.label)}
                        className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-left text-xs hover:border-indigo-500 dark:border-slate-700 dark:bg-slate-900"
                      >
                        <strong className="mr-1.5">{opt.label}.</strong>
                        {opt.text}
                      </button>
                    ))}
                  </div>
                  <button
                    onClick={() => void handleAnswerQuiz("", true)}
                    className="mt-2 text-xs font-medium text-indigo-600 hover:underline"
                  >
                    Request a Hint
                  </button>
                </div>
              )}
            </div>
          )}

          {messages.length === 0 ? (
            <div className="mx-auto flex max-w-2xl flex-col items-center justify-center py-12 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950 dark:text-indigo-300">
                <Bot className="h-6 w-6" />
              </div>
              <h2 className="mt-4 text-xl font-semibold text-slate-900 dark:text-slate-100">
                How can I help you prepare today?
              </h2>
              <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400">
                Ask TNPSC syllabus questions, Tamil/English concepts, aptitude math, or upload study PDFs and images.
              </p>

              <div className="mt-6 grid w-full gap-2.5 sm:grid-cols-2">
                {(suggestions.length > 0
                  ? suggestions
                  : [
                      "Explain the Indian Constitution in simple Tamil.",
                      "Teach me percentage calculations with worked examples.",
                      "Give me five Group IV practice questions.",
                      "Explain the differences between Lok Sabha and Rajya Sabha.",
                    ]
                ).map((s) => (
                  <button
                    key={s}
                    onClick={() => void handleSend(s)}
                    className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-left text-xs font-medium text-slate-700 transition hover:border-indigo-400 hover:bg-indigo-50/40 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-5">
              {messages.map((m) => (
                <div
                  key={m.id}
                  className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}
                >
                  <div
                    className={`max-w-[90%] rounded-xl px-4 py-3 ${
                      m.role === "user"
                        ? "bg-slate-900 text-white dark:bg-indigo-600"
                        : "w-full border border-slate-200 bg-slate-50/60 text-slate-900 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-100"
                    }`}
                  >
                    {m.role === "user" ? (
                      <p className="whitespace-pre-wrap text-sm">{m.content}</p>
                    ) : m.content ? (
                      <SafeMarkdownHtml markdown={m.content} />
                    ) : (
                      <div className="flex items-center gap-2 text-xs text-slate-500">
                        <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />
                        <span>{activityLabel || "Preparing response..."}</span>
                      </div>
                    )}
                  </div>

                  {/* Message Actions */}
                  {m.content && !m.id.startsWith("tmp-") && (
                    <div className="mt-1.5 flex flex-wrap items-center gap-2 px-1 text-[11px] text-slate-500">
                      <button
                        onClick={() => {
                          void navigator.clipboard.writeText(m.content);
                          setCopiedId(m.id);
                          setTimeout(() => setCopiedId(null), 1500);
                        }}
                        className="inline-flex items-center gap-1 hover:text-slate-800 dark:hover:text-slate-200"
                      >
                        {copiedId === m.id ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                        Copy
                      </button>

                      {m.role === "user" ? (
                        <button
                          onClick={() => void handleBranch(m.id)}
                          className="inline-flex items-center gap-1 hover:text-slate-800 dark:hover:text-slate-200"
                        >
                          <GitBranch className="h-3 w-3" />
                          Branch
                        </button>
                      ) : (
                        <>
                          <button
                            onClick={() => void handleRegenerate(m.id)}
                            className="inline-flex items-center gap-1 hover:text-slate-800 dark:hover:text-slate-200"
                          >
                            <RefreshCw className="h-3 w-3" />
                            Regenerate
                          </button>
                          <button
                            onClick={() =>
                              void apiClient
                                .copilotFeedbackMessage(m.id, { feedback_type: "HELPFUL" })
                                .then(() => showToast("Marked helpful"))
                            }
                            className="inline-flex items-center gap-1 hover:text-emerald-600"
                          >
                            <ThumbsUp className="h-3 w-3" />
                          </button>
                          <button
                            onClick={() =>
                              void apiClient
                                .copilotFeedbackMessage(m.id, { feedback_type: "UNHELPFUL" })
                                .then(() => showToast("Feedback recorded"))
                            }
                            className="inline-flex items-center gap-1 hover:text-red-600"
                          >
                            <ThumbsDown className="h-3 w-3" />
                          </button>
                          <button
                            onClick={() =>
                              void apiClient
                                .copilotSaveNote(m.id)
                                .then(() => showToast("Saved to Personal Notes"))
                            }
                            className="inline-flex items-center gap-1 hover:text-indigo-600"
                          >
                            <FileText className="h-3 w-3" />
                            Save Note
                          </button>
                          <button
                            onClick={() =>
                              void apiClient
                                .copilotBookmark(m.id)
                                .then(() => showToast("Bookmarked"))
                            }
                            className="inline-flex items-center gap-1 hover:text-indigo-600"
                          >
                            <Bookmark className="h-3 w-3" />
                            Bookmark
                          </button>
                          {(m.sources?.length ?? 0) > 0 && (
                            <button
                              onClick={() => {
                                setActiveSources(m.sources ?? []);
                                setRightPanelOpen(true);
                              }}
                              className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:underline"
                            >
                              <BookOpen className="h-3 w-3" />
                              {m.sources?.length} Sources
                            </button>
                          )}
                        </>
                      )}
                    </div>
                  )}

                  {m.role === "assistant" && (m.follow_up_suggestions?.length ?? 0) > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {m.follow_up_suggestions!.map((f) => (
                        <button
                          key={f}
                          onClick={() => void handleSend(f)}
                          className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] text-slate-700 hover:border-indigo-400 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
                        >
                          {f}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ))}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        {/* Chat Input Composer */}
        <footer className="border-t border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-950">
          {attachments.length > 0 && (
            <div className="mx-auto mb-2 flex max-w-3xl flex-wrap gap-1.5">
              {attachments.map((att) => (
                <span
                  key={att.id}
                  className="inline-flex items-center gap-1.5 rounded-md border border-indigo-200 bg-indigo-50 px-2 py-1 text-xs text-indigo-700 dark:border-indigo-900 dark:bg-indigo-950 dark:text-indigo-300"
                >
                  <FileText className="h-3 w-3" />
                  {att.original_filename}
                  <button
                    onClick={() => setAttachments((p) => p.filter((x) => x.id !== att.id))}
                    aria-label="Remove attachment"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
            </div>
          )}

          <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-xl border border-slate-300 bg-slate-50 p-2 focus-within:border-indigo-500 dark:border-slate-700 dark:bg-slate-900">
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,.txt,.md,.csv,.xlsx,.png,.jpg,.jpeg"
              className="hidden"
              onChange={(e) => void handleFileUpload(e.target.files)}
            />
            <button
              type="button"
              disabled={uploading || isStreaming}
              onClick={() => fileInputRef.current?.click()}
              title="Attach PDF, Document, or Image"
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-200 disabled:opacity-50 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Paperclip className="h-4 w-4" />}
            </button>

            <textarea
              rows={1}
              value={composer}
              onChange={(e) => setComposer(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void handleSend();
                }
              }}
              placeholder="Ask anything in English, தமிழ், or Tanglish... (Shift+Enter for new line)"
              className="max-h-36 flex-1 resize-none bg-transparent py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none dark:text-slate-100"
            />

            {isStreaming ? (
              <button
                type="button"
                onClick={() => void handleStop()}
                className="inline-flex items-center gap-1 rounded-lg bg-red-600 px-3 py-2 text-xs font-medium text-white hover:bg-red-700"
              >
                <Square className="h-3.5 w-3.5" />
                Stop
              </button>
            ) : (
              <button
                type="button"
                disabled={!composer.trim()}
                onClick={() => void handleSend()}
                className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-40"
              >
                <Send className="h-3.5 w-3.5" />
                Send
              </button>
            )}
          </div>
        </footer>
      </main>

      {/* Collapsible Right Panel: Source References */}
      {rightPanelOpen && (
        <aside className="hidden w-80 flex-shrink-0 flex-col border-l border-slate-200 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50 xl:flex">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
            Verified Source References
          </h3>
          <div className="mt-3 flex-1 space-y-2.5 overflow-y-auto">
            {activeSources.length === 0 ? (
              <p className="text-xs text-slate-500">
                Citations from official TNPSC documents, study materials, or your uploaded files appear here.
              </p>
            ) : (
              activeSources.map((s, idx) => (
                <div
                  key={`${s.source_title}-${idx}`}
                  className="rounded-lg border border-slate-200 bg-white p-2.5 text-xs dark:border-slate-800 dark:bg-slate-900"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-semibold text-slate-900 dark:text-slate-100">
                      [{idx + 1}] {s.source_title}
                    </span>
                    {s.source_page_number && (
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        p.{s.source_page_number}
                      </span>
                    )}
                  </div>
                  {s.source_authority && (
                    <span className="mt-1 inline-block rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-medium text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                      {s.source_authority}
                    </span>
                  )}
                  {s.supporting_passage && (
                    <p className="mt-1.5 line-clamp-4 text-[11px] leading-relaxed text-slate-600 dark:text-slate-400">
                      {s.supporting_passage}
                    </p>
                  )}
                  {s.source_url && (
                    <a
                      href={s.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-1.5 inline-block text-[11px] font-medium text-indigo-600 hover:underline"
                    >
                      Open Official Source →
                    </a>
                  )}
                </div>
              ))
            )}
          </div>
        </aside>
      )}

      {/* Student Memory Modal */}
      {memoryOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-950">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                Learning Memory Preferences
              </h3>
              <button onClick={() => setMemoryOpen(false)}>
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Control what Copilot remembers about your study goals and preferred explanation style.
            </p>
            <div className="mt-4 flex gap-2">
              <select
                value={newMemoryType}
                onChange={(e) => setNewMemoryType(e.target.value)}
                className="rounded-md border border-slate-300 px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
              >
                <option value="STUDY_GOAL">Study Goal</option>
                <option value="PREFERRED_LANGUAGE">Preferred Language</option>
                <option value="EXPLANATION_STYLE">Explanation Style</option>
                <option value="TARGET_EXAM">Target Exam</option>
              </select>
              <input
                value={newMemoryValue}
                onChange={(e) => setNewMemoryValue(e.target.value)}
                placeholder="e.g., Explain polity in Tamil + English"
                className="flex-1 rounded-md border border-slate-300 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
              />
              <button
                onClick={async () => {
                  if (!newMemoryValue.trim()) return;
                  await apiClient.copilotCreateMemory({
                    memory_type: newMemoryType,
                    memory_value: newMemoryValue,
                  });
                  setNewMemoryValue("");
                  setMemories(await apiClient.copilotListMemory());
                }}
                className="rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white"
              >
                Save
              </button>
            </div>
            <div className="mt-4 max-h-60 space-y-2 overflow-y-auto">
              {memories.map((mem) => (
                <div
                  key={mem.id}
                  className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 text-xs dark:border-slate-800"
                >
                  <div>
                    <span className="font-semibold text-indigo-600">{mem.memory_type}</span>
                    <p className="text-slate-700 dark:text-slate-300">{mem.memory_value}</p>
                  </div>
                  <button
                    onClick={async () => {
                      await apiClient.copilotDeleteMemory(mem.id);
                      setMemories(await apiClient.copilotListMemory());
                    }}
                    className="text-red-600 hover:underline"
                  >
                    Delete
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
