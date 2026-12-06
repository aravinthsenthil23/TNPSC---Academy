import { useEffect, useState, type FormEvent } from "react";
import { BookOpen, ExternalLink, FileText, Search, ShieldCheck } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { useToast } from "@/contexts/ToastContext";
import { API_BASE_URL, ApiClientError, apiClient } from "@/lib/api-client";
import type { ExamCategory, KnowledgeSearchResponse, KnowledgeSearchResultItem } from "@/types";

export function StudentKnowledgeSearchPage() {
  const { i18n } = useTranslation();
  const { toast } = useToast();
  const isTamil = i18n.language === "ta";

  const [exams, setExams] = useState<ExamCategory[]>([]);
  const [query, setQuery] = useState("");
  const [language, setLanguage] = useState<string>("");
  const [examCategoryId, setExamCategoryId] = useState<string>("");
  const [documentType, setDocumentType] = useState<string>("");
  const [mode, setMode] = useState<"hybrid" | "keyword" | "semantic">("hybrid");

  const [searching, setSearching] = useState(false);
  const [response, setResponse] = useState<KnowledgeSearchResponse | null>(null);
  const [previewItem, setPreviewItem] = useState<KnowledgeSearchResultItem | null>(null);

  useEffect(() => {
    void apiClient
      .listPublishedExams()
      .then(setExams)
      .catch(() => setExams([]));
  }, []);

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault();
    if (query.trim().length < 2) {
      toast({ variant: "info", title: "Enter at least 2 characters to search." });
      return;
    }
    setSearching(true);
    try {
      const res = await apiClient.searchPublishedKnowledge({
        query: query.trim(),
        language: language || undefined,
        exam_category_id: examCategoryId || undefined,
        document_type: documentType || undefined,
        mode,
        top_k: 8,
      });
      setResponse(res);
    } catch (err) {
      toast({
        variant: "error",
        title: "Knowledge search failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          {isTamil ? "சரிபார்க்கப்பட்ட அறிவுத் தள தேடல்" : "Verified Knowledge Base Search"}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {isTamil
            ? "TNPSC அங்கீகரிக்கப்பட்ட மற்றும் வெளியிடப்பட்ட அதிகாரப்பூர்வ ஆவணங்களில் தமிழ் மற்றும் ஆங்கிலத் தேடல்."
            : "Search strictly across published and verified official TNPSC syllabi, notifications, question archives, and textbooks."}
        </p>
      </div>

      <Card>
        <CardContent className="pt-6">
          <form onSubmit={(e) => void handleSearch(e)} className="space-y-4">
            <div className="flex flex-col gap-2 sm:flex-row">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
                <Input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder={
                    isTamil
                      ? "திருக்குறள், இந்திய அரசியலமைப்பு, Group IV..."
                      : "Search official TNPSC syllabus topics, Group IV VAO rules, திருக்குறள்..."
                  }
                  className="pl-9"
                />
              </div>
              <Button type="submit" variant="accent" disabled={searching}>
                {searching ? "Searching..." : isTamil ? "தேடு" : "Search Knowledge"}
              </Button>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <select
                aria-label="Exam filter"
                value={examCategoryId}
                onChange={(e) => setExamCategoryId(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-3 text-sm"
              >
                <option value="">All Examinations</option>
                {exams.map((ex) => (
                  <option key={ex.id} value={ex.id}>
                    {isTamil ? ex.name_ta : ex.name_en}
                  </option>
                ))}
              </select>

              <select
                aria-label="Language filter"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-3 text-sm"
              >
                <option value="">All Languages (EN / தமிழ்)</option>
                <option value="en">English</option>
                <option value="ta">Tamil (தமிழ்)</option>
              </select>

              <select
                aria-label="Document type filter"
                value={documentType}
                onChange={(e) => setDocumentType(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-3 text-sm"
              >
                <option value="">All Document Types</option>
                <option value="OFFICIAL_SYLLABUS">Official Syllabus</option>
                <option value="OFFICIAL_NOTIFICATION">Official Notification</option>
                <option value="PREVIOUS_YEAR_QUESTION_PAPER">Previous Year Paper</option>
                <option value="OFFICIAL_ANSWER_KEY">Official Answer Key</option>
                <option value="TEXTBOOK_SAMACHEER">Samacheer Textbook</option>
                <option value="GOVERNMENT_SCHEME">Government Scheme</option>
              </select>

              <select
                aria-label="Retrieval mode"
                value={mode}
                onChange={(e) => setMode(e.target.value as "hybrid" | "keyword" | "semantic")}
                className="h-9 rounded-md border border-input bg-background px-3 text-sm"
              >
                <option value="hybrid">Hybrid (Semantic + Keyword)</option>
                <option value="keyword">Keyword / Trigram Match</option>
                <option value="semantic">Semantic Vector Search</option>
              </select>
            </div>
          </form>
        </CardContent>
      </Card>

      {response && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
            <span>
              Found <strong>{response.result_count}</strong> verified passages · Detected language:{" "}
              <strong>{response.detected_language.toUpperCase()}</strong> · Mode:{" "}
              <strong>{response.mode_used}</strong>
            </span>
            <span>Latency: {response.response_time_ms} ms</span>
          </div>

          {response.results.length === 0 ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">No Verified Excerpts Found</CardTitle>
                <CardDescription>
                  No published official knowledge passages matched your query. Try broadening the
                  examination or language filters.
                </CardDescription>
              </CardHeader>
            </Card>
          ) : (
            <div className="space-y-3">
              {response.results.map((item) => (
                <Card key={item.chunk_id}>
                  <CardHeader className="pb-2">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <CardTitle className="flex items-center gap-2 text-base">
                          <BookOpen className="h-4 w-4 text-accent" />
                          {item.document_title}
                        </CardTitle>
                        <CardDescription className="mt-1 flex flex-wrap items-center gap-2 text-xs">
                          <Badge variant="success">
                            <ShieldCheck className="mr-1 h-3 w-3" />
                            {item.source_authority}
                          </Badge>
                          {item.examination_category && (
                            <Badge variant="outline">{item.examination_category}</Badge>
                          )}
                          {item.page_number != null && (
                            <span>Page {item.page_number}</span>
                          )}
                          <span>v{item.document_version}</span>
                          <span>Score: {item.relevance_score.toFixed(3)}</span>
                        </CardDescription>
                      </div>

                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => setPreviewItem(item)}
                      >
                        <FileText className="h-3.5 w-3.5" />
                        Inspect Source
                      </Button>
                    </div>
                  </CardHeader>
                  <CardContent>
                    {item.section_title && (
                      <div className="mb-1 text-xs font-semibold text-accent">
                        {item.section_title}
                      </div>
                    )}
                    <p className="whitespace-pre-wrap text-sm leading-relaxed">
                      {item.relevant_text}
                    </p>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      <Dialog
        open={Boolean(previewItem)}
        onOpenChange={(open) => {
          if (!open) setPreviewItem(null);
        }}
        title={previewItem?.document_title ?? "Source Citation"}
        description={
          previewItem
            ? `Published v${previewItem.document_version} · Page ${previewItem.page_number ?? "-"} · ${previewItem.source_authority}`
            : undefined
        }
        className="max-w-4xl"
      >
        {previewItem && (
          <div className="space-y-3">
            <iframe
              title={previewItem.document_title}
              src={`${API_BASE_URL}/knowledge/documents/${previewItem.document_id}/preview`}
              className="h-[60vh] w-full rounded border bg-background"
            />
            <div className="flex justify-end">
              <a
                href={`${API_BASE_URL}/knowledge/documents/${previewItem.document_id}/preview`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline"
              >
                Open source in new tab <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          </div>
        )}
      </Dialog>
    </div>
  );
}
