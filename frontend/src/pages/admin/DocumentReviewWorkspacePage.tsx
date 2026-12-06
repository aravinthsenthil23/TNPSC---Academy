import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  Archive,
  ArrowLeft,
  CheckCircle2,
  FileText,
  Globe,
  RefreshCw,
  Save,
  XCircle,
} from "lucide-react";
import { useNavigate, useParams } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { API_BASE_URL, ApiClientError, apiClient } from "@/lib/api-client";
import type {
  DocumentChunk,
  DocumentDetailResponse,
  DocumentPage,
  ExamCategory,
  SubjectItem,
} from "@/types";

export function DocumentReviewWorkspacePage({ basePath }: { basePath: "/admin" | "/content-studio" }) {
  const { documentId } = useParams<{ documentId: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { toast } = useToast();

  const canPublish =
    user?.roles.includes("ADMIN") ||
    user?.roles.includes("SUPER_ADMIN") ||
    user?.permissions.includes("MANAGE_EXAMS");

  const [detail, setDetail] = useState<DocumentDetailResponse | null>(null);
  const [pages, setPages] = useState<DocumentPage[]>([]);
  const [chunks, setChunks] = useState<DocumentChunk[]>([]);
  const [exams, setExams] = useState<ExamCategory[]>([]);
  const [subjects, setSubjects] = useState<SubjectItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [rightTab, setRightTab] = useState<"metadata" | "pages" | "chunks" | "ai">("metadata");

  // Editable fields
  const [title, setTitle] = useState("");
  const [titleTa, setTitleTa] = useState("");
  const [description, setDescription] = useState("");
  const [documentType, setDocumentType] = useState("OFFICIAL_SYLLABUS");
  const [language, setLanguage] = useState("en");
  const [examCategoryId, setExamCategoryId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [examYear, setExamYear] = useState("");
  const [notifNumber, setNotifNumber] = useState("");
  const [reviewNotes, setReviewNotes] = useState("");
  const [busy, setBusy] = useState(false);

  const [rejectDialogOpen, setRejectDialogOpen] = useState(false);
  const [rejectReason, setRejectReason] = useState("");

  const loadAll = useCallback(async () => {
    if (!documentId) return;
    setLoading(true);
    try {
      const [det, pgList, chList, examList, subjList] = await Promise.all([
        apiClient.adminGetDocumentDetail(documentId),
        apiClient.adminGetDocumentPages(documentId),
        apiClient.adminGetDocumentChunks(documentId),
        apiClient.adminListExams(),
        apiClient.adminListSubjects(),
      ]);
      setDetail(det);
      setPages(pgList);
      setChunks(chList);
      setExams(examList);
      setSubjects(subjList);

      const d = det.document;
      setTitle(d.title);
      setTitleTa(d.title_ta ?? "");
      setDescription(d.description ?? "");
      setDocumentType(d.document_type);
      setLanguage(d.original_language);
      setExamCategoryId(d.exam_category_id ?? "");
      setSubjectId(d.subject_id ?? "");
      setExamYear(d.examination_year ? String(d.examination_year) : "");
      setNotifNumber(d.notification_number ?? "");
      setReviewNotes(d.review_notes ?? "");
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to load document review workspace",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setLoading(false);
    }
  }, [documentId, toast]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSaveMetadata = async (e: FormEvent) => {
    e.preventDefault();
    if (!documentId) return;
    setBusy(true);
    try {
      await apiClient.adminUpdateDocument(documentId, {
        title: title.trim(),
        title_ta: titleTa.trim() || undefined,
        description: description.trim() || undefined,
        document_type: documentType,
        original_language: language,
        exam_category_id: examCategoryId || undefined,
        subject_id: subjectId || undefined,
        examination_year: examYear ? Number(examYear) : undefined,
        notification_number: notifNumber.trim() || undefined,
        review_notes: reviewNotes.trim() || undefined,
      });
      toast({ variant: "success", title: "Metadata updated" });
      await loadAll();
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to save metadata",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setBusy(false);
    }
  };

  const handleAction = async (action: "approve" | "publish" | "archive" | "reindex") => {
    if (!documentId) return;
    setBusy(true);
    try {
      if (action === "approve") {
        await apiClient.adminApproveDocument(documentId, reviewNotes || undefined);
        toast({ variant: "success", title: "Document verified & approved" });
      } else if (action === "publish") {
        await apiClient.adminPublishDocument(documentId, reviewNotes || undefined);
        toast({ variant: "success", title: "Document published to Student Knowledge Base" });
      } else if (action === "archive") {
        await apiClient.adminArchiveDocument(documentId, reviewNotes || undefined);
        toast({ variant: "info", title: "Document archived and vectors deactivated" });
      } else if (action === "reindex") {
        await apiClient.adminReindexDocument(documentId);
        toast({ variant: "success", title: "Zero-downtime re-index completed/queued" });
      }
      await loadAll();
    } catch (err) {
      toast({
        variant: "error",
        title: `Action failed (${action})`,
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setBusy(false);
    }
  };

  const handleRejectSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!documentId || !rejectReason.trim()) return;
    setBusy(true);
    try {
      await apiClient.adminRejectDocument(documentId, rejectReason.trim());
      setRejectDialogOpen(false);
      setRejectReason("");
      toast({ variant: "info", title: "Document rejected" });
      await loadAll();
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to reject document",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setBusy(false);
    }
  };

  if (loading || !detail) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-9 w-64" />
        <div className="grid gap-6 lg:grid-cols-2">
          <Skeleton className="h-[560px]" />
          <Skeleton className="h-[560px]" />
        </div>
      </div>
    );
  }

  const doc = detail.document;

  return (
    <div className="space-y-4">
      {/* Top Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            size="sm"
            onClick={() => navigate(`${basePath}/study-materials`)}
          >
            <ArrowLeft className="h-4 w-4" />
            Document Library
          </Button>
          <div>
            <h1 className="text-lg font-semibold leading-tight">{doc.title}</h1>
            <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <Badge variant="outline">{doc.processing_status}</Badge>
              <Badge
                variant={
                  doc.verification_status === "VERIFIED"
                    ? "success"
                    : doc.verification_status === "REJECTED"
                    ? "destructive"
                    : "warning"
                }
              >
                {doc.verification_status}
              </Badge>
              <Badge variant={doc.publication_status === "PUBLISHED" ? "success" : "muted"}>
                {doc.publication_status}
              </Badge>
              <span>v{detail.latest_version_number}</span>
              {doc.ocr_avg_confidence != null && (
                <span>OCR Confidence: {doc.ocr_avg_confidence.toFixed(1)}%</span>
              )}
              {doc.ai_classification_uncertain && (
                <Badge variant="warning">
                  <AlertTriangle className="mr-1 h-3 w-3" />
                  Uncertain Classification
                </Badge>
              )}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="outline"
            disabled={busy}
            onClick={() => void handleAction("reindex")}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Re-index
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={busy}
            onClick={() => setRejectDialogOpen(true)}
          >
            <XCircle className="h-3.5 w-3.5 text-destructive" />
            Reject
          </Button>
          <Button
            size="sm"
            variant="accent"
            disabled={busy}
            onClick={() => void handleAction("approve")}
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            Verify &amp; Approve
          </Button>
          {canPublish && (
            <Button
              size="sm"
              variant="default"
              disabled={busy}
              onClick={() => void handleAction("publish")}
            >
              <Globe className="h-3.5 w-3.5" />
              Publish
            </Button>
          )}
          <Button
            size="sm"
            variant="outline"
            disabled={busy}
            onClick={() => void handleAction("archive")}
          >
            <Archive className="h-3.5 w-3.5" />
            Archive
          </Button>
        </div>
      </div>

      {/* Split-Screen Review Layout */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Original Document Preview & Provenance */}
        <div className="space-y-4 lg:col-span-6">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2 text-sm">
                <FileText className="h-4 w-4 text-accent" />
                Original Document Preview (Private MinIO Stream)
              </CardTitle>
              <CardDescription className="text-xs">
                SHA-256: <span className="font-mono">{doc.checksum.slice(0, 24)}...</span> ·{" "}
                {(doc.file_size / 1024).toFixed(1)} KB · {doc.mime_type}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <iframe
                title={`Preview ${doc.title}`}
                src={`${API_BASE_URL}/admin/knowledge/documents/${doc.id}/preview`}
                className="h-[520px] w-full rounded border bg-background"
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Review Audit Trail</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {detail.review_history.length === 0 ? (
                <p className="text-muted-foreground">No review transitions recorded yet.</p>
              ) : (
                detail.review_history.map((rh) => (
                  <div key={rh.id} className="rounded border px-2.5 py-1.5">
                    <div className="font-medium">
                      {rh.previous_status} -&gt; {rh.new_status}
                    </div>
                    {rh.review_notes && (
                      <div className="text-muted-foreground">{rh.review_notes}</div>
                    )}
                    <div className="text-[11px] text-muted-foreground">
                      {new Date(rh.created_at).toLocaleString()}
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>

        {/* Right: Metadata Editor, Extracted Pages, Chunks, AI Structured JSON */}
        <div className="space-y-4 lg:col-span-6">
          <div className="flex flex-wrap gap-2">
            {(
              [
                { id: "metadata", label: "Editable Metadata" },
                { id: "pages", label: `Extracted Pages (${pages.length})` },
                { id: "chunks", label: `Chunks (${chunks.length})` },
                { id: "ai", label: "AI Structured JSON" },
              ] as const
            ).map((t) => (
              <Button
                key={t.id}
                size="sm"
                variant={rightTab === t.id ? "accent" : "outline"}
                onClick={() => setRightTab(t.id)}
              >
                {t.label}
              </Button>
            ))}
          </div>

          {rightTab === "metadata" && (
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Classification &amp; Syllabus Linkage</CardTitle>
                <CardDescription className="text-xs">
                  Verify or override AI-suggested classification fields before publishing.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={(e) => void handleSaveMetadata(e)} className="space-y-3 text-xs">
                  <div className="space-y-1">
                    <Label htmlFor="doc-title">Title (English)</Label>
                    <Input id="doc-title" value={title} onChange={(e) => setTitle(e.target.value)} />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="doc-title-ta">Title (Tamil)</Label>
                    <Input
                      id="doc-title-ta"
                      value={titleTa}
                      onChange={(e) => setTitleTa(e.target.value)}
                    />
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="space-y-1">
                      <Label htmlFor="doc-type">Document Type</Label>
                      <select
                        id="doc-type"
                        value={documentType}
                        onChange={(e) => setDocumentType(e.target.value)}
                        className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                      >
                        <option value="OFFICIAL_SYLLABUS">Official Syllabus</option>
                        <option value="OFFICIAL_NOTIFICATION">Official Notification</option>
                        <option value="PREVIOUS_YEAR_QUESTION_PAPER">Previous Year Paper</option>
                        <option value="OFFICIAL_ANSWER_KEY">Official Answer Key</option>
                        <option value="TEXTBOOK_SAMACHEER">Samacheer Textbook</option>
                        <option value="GOVERNMENT_SCHEME">Government Scheme</option>
                        <option value="CURRENT_AFFAIRS">Current Affairs</option>
                        <option value="INTERNAL_STUDY_NOTE">Internal Study Note</option>
                      </select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="doc-lang">Language</Label>
                      <select
                        id="doc-lang"
                        value={language}
                        onChange={(e) => setLanguage(e.target.value)}
                        className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                      >
                        <option value="en">English (en)</option>
                        <option value="ta">Tamil (ta)</option>
                        <option value="both">Bilingual (both)</option>
                      </select>
                    </div>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="space-y-1">
                      <Label htmlFor="doc-exam">Examination Category</Label>
                      <select
                        id="doc-exam"
                        value={examCategoryId}
                        onChange={(e) => setExamCategoryId(e.target.value)}
                        className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                      >
                        <option value="">Unassigned</option>
                        {exams.map((ex) => (
                          <option key={ex.id} value={ex.id}>
                            {ex.name_en} ({ex.code})
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="doc-subj">Subject</Label>
                      <select
                        id="doc-subj"
                        value={subjectId}
                        onChange={(e) => setSubjectId(e.target.value)}
                        className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                      >
                        <option value="">Unassigned</option>
                        {subjects.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name_en}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="space-y-1">
                      <Label htmlFor="doc-year">Examination Year</Label>
                      <Input
                        id="doc-year"
                        type="number"
                        value={examYear}
                        onChange={(e) => setExamYear(e.target.value)}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="doc-notif">Notification Number</Label>
                      <Input
                        id="doc-notif"
                        value={notifNumber}
                        onChange={(e) => setNotifNumber(e.target.value)}
                      />
                    </div>
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="doc-notes">Reviewer Notes</Label>
                    <Input
                      id="doc-notes"
                      value={reviewNotes}
                      onChange={(e) => setReviewNotes(e.target.value)}
                      placeholder="Notes recorded in audit/review history"
                    />
                  </div>
                  <Button type="submit" variant="accent" size="sm" disabled={busy}>
                    <Save className="h-3.5 w-3.5" />
                    Save Metadata
                  </Button>
                </form>
              </CardContent>
            </Card>
          )}

          {rightTab === "pages" && (
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Extracted Page Text &amp; OCR Diagnostics</CardTitle>
              </CardHeader>
              <CardContent className="max-h-[540px] space-y-3 overflow-y-auto">
                {pages.length === 0 ? (
                  <p className="text-xs text-muted-foreground">
                    No extracted pages found yet. Run Document Processing first.
                  </p>
                ) : (
                  pages.map((p) => (
                    <div key={p.id} className="rounded border p-3 text-xs">
                      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold">Page {p.page_number}</span>
                        <div className="flex items-center gap-1.5">
                          <Badge variant="outline">{p.extraction_method}</Badge>
                          {p.ocr_confidence != null && (
                            <Badge variant={p.low_confidence_flag ? "warning" : "success"}>
                              OCR {p.ocr_confidence.toFixed(1)}%
                            </Badge>
                          )}
                          {p.low_confidence_flag && (
                            <Badge variant="destructive">Low OCR Confidence</Badge>
                          )}
                        </div>
                      </div>
                      <pre className="whitespace-pre-wrap font-sans leading-relaxed text-muted-foreground">
                        {p.extracted_text || "(Empty extracted text)"}
                      </pre>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          )}

          {rightTab === "chunks" && (
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Knowledge Chunks ({chunks.length})</CardTitle>
              </CardHeader>
              <CardContent className="max-h-[540px] space-y-2 overflow-y-auto">
                {chunks.length === 0 ? (
                  <p className="text-xs text-muted-foreground">No chunks generated yet.</p>
                ) : (
                  chunks.map((c) => (
                    <div key={c.id} className="rounded border p-2.5 text-xs">
                      <div className="mb-1 flex flex-wrap items-center justify-between gap-2 font-medium">
                        <span>
                          Chunk #{c.chunk_index + 1} · {c.language.toUpperCase()} · {c.token_count}{" "}
                          tokens
                        </span>
                        <span>
                          Pages {c.start_page ?? "-"}-{c.end_page ?? "-"}
                        </span>
                      </div>
                      {c.section_title && (
                        <div className="mb-1 text-accent">{c.section_title}</div>
                      )}
                      <p className="whitespace-pre-wrap text-muted-foreground">{c.content}</p>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          )}

          {rightTab === "ai" && (
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">AI Structured Extraction Payload</CardTitle>
              </CardHeader>
              <CardContent>
                <pre className="max-h-[520px] overflow-auto rounded border bg-muted/40 p-3 text-xs">
                  {JSON.stringify(doc.ai_structured_data ?? { note: "No AI structured output recorded (either queued, plain non-AI ingestion, or GEMINI_API_KEY not configured)." }, null, 2)}
                </pre>
              </CardContent>
            </Card>
          )}
        </div>
      </div>

      <Dialog
        open={rejectDialogOpen}
        onOpenChange={setRejectDialogOpen}
        title="Reject Document"
        description="Provide a mandatory review reason. Rejected documents remain excluded from Student Search."
      >
        <form onSubmit={(e) => void handleRejectSubmit(e)} className="space-y-3">
          <div className="space-y-1">
            <Label htmlFor="reject-reason">Rejection Reason</Label>
            <Input
              id="reject-reason"
              required
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              placeholder="e.g., Superseded official notification or illegible scan"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setRejectDialogOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="destructive" disabled={busy || !rejectReason.trim()}>
              Confirm Rejection
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
