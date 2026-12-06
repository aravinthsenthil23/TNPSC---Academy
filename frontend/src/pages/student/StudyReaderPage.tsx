import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Bookmark,
  CheckCircle2,
  Eye,
  Flag,
  Highlighter,
  Maximize2,
  Minimize2,
  PanelLeft,
  Search,
  StickyNote,
} from "lucide-react";
import { useNavigate, useParams } from "react-router-dom";

import { SafeRichHtml } from "@/components/learning/SafeRichHtml";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/contexts/ToastContext";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type {
  ReadingProgressItem,
  StudentHighlight,
  StudyMaterialDetail,
  StudyMaterialSummary,
} from "@/types";

export function StudyReaderPage() {
  const { materialId } = useParams<{ materialId: string }>();
  const navigate = useNavigate();
  const { toast } = useToast();

  const [material, setMaterial] = useState<StudyMaterialDetail | null>(null);
  const [related, setRelated] = useState<StudyMaterialSummary[]>([]);
  const [highlights, setHighlights] = useState<StudentHighlight[]>([]);
  const [progress, setProgress] = useState<ReadingProgressItem | null>(null);
  const [loading, setLoading] = useState(true);

  // Reader UX settings
  const [readerLang, setReaderLang] = useState<"en" | "ta" | "both">("en");
  const [fontSize, setFontSize] = useState<"sm" | "base" | "lg">("base");
  const [readingWidth, setReadingWidth] = useState<"narrow" | "comfortable" | "wide">("comfortable");
  const [focusMode, setFocusMode] = useState(false);
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);
  const [inPageQuery, setInPageQuery] = useState("");

  // Text selection, Highlight, Note & Error feedback dialogs
  const [selectedText, setSelectedText] = useState("");
  const [highlightColor, setHighlightColor] = useState("yellow");
  const [highlightAnnotation, setHighlightAnnotation] = useState("");
  const [noteOpen, setNoteOpen] = useState(false);
  const [noteTitle, setNoteTitle] = useState("");
  const [noteContent, setNoteContent] = useState("");
  const [feedbackOpen, setFeedbackOpen] = useState(false);
  const [feedbackCat, setFeedbackCat] = useState("INCORRECT_EXPLANATION");
  const [feedbackDesc, setFeedbackDesc] = useState("");

  const loadData = useCallback(async () => {
    if (!materialId) return;
    setLoading(true);
    try {
      const [det, rel, hls, progList] = await Promise.all([
        apiClient.getPublishedStudyMaterial(materialId),
        apiClient.getRelatedStudyMaterials(materialId),
        apiClient.listHighlights(materialId),
        apiClient.listReadingProgress(),
      ]);
      setMaterial(det);
      setRelated(rel);
      setHighlights(hls);
      const found = progList.find((p) => p.resource_id === materialId) ?? null;
      setProgress(found);
      if (det.language === "ta" || det.language === "both") {
        setReaderLang(det.language as "ta" | "both");
      }

      // Record IN_PROGRESS access (never auto-completes)
      const updatedProg = await apiClient.upsertReadingProgress({
        resource_type: "STUDY_MATERIAL",
        resource_id: materialId,
        active_seconds_delta: 0,
      });
      setProgress(updatedProg);
    } catch (err) {
      toast({
        variant: "error",
        title: "Unable to open study material",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setLoading(false);
    }
  }, [materialId, toast]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  // Track active reading heartbeat only while tab is visible
  useEffect(() => {
    if (!materialId) return;
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        void apiClient
          .upsertReadingProgress({
            resource_type: "STUDY_MATERIAL",
            resource_id: materialId,
            active_seconds_delta: 30,
          })
          .then(setProgress)
          .catch(() => {});
      }
    }, 30000);
    return () => window.clearInterval(timer);
  }, [materialId]);

  const activeVersion = useMemo(() => material?.versions[0] ?? null, [material]);

  const tocHeadings = useMemo(() => {
    const htmlStr = activeVersion?.content_en || activeVersion?.content_ta || "";
    const matches = Array.from(htmlStr.matchAll(/<h[23][^>]*>(.*?)<\/h[23]>/gi));
    return matches.map((m) => m[1].replace(/<[^>]+>/g, "").trim()).filter(Boolean);
  }, [activeVersion]);

  const handleCaptureSelection = () => {
    const sel = window.getSelection()?.toString().trim() ?? "";
    if (sel.length >= 2) {
      setSelectedText(sel.slice(0, 1500));
      toast({ variant: "info", title: "Selection captured for highlighting or notes." });
    }
  };

  const handleSaveHighlight = async () => {
    if (!activeVersion || !selectedText.trim()) return;
    try {
      await apiClient.createHighlight({
        study_material_version_id: activeVersion.id,
        selected_text: selectedText.trim(),
        highlight_color: highlightColor,
        annotation: highlightAnnotation.trim() || undefined,
      });
      setSelectedText("");
      setHighlightAnnotation("");
      setHighlights(await apiClient.listHighlights(materialId));
      toast({ variant: "success", title: "Highlight saved" });
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to save highlight",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  const handleBookmark = async () => {
    if (!material) return;
    try {
      await apiClient.createBookmark({
        resource_type: "STUDY_MATERIAL",
        resource_id: material.id,
        title_snapshot: material.title_en,
      });
      toast({ variant: "success", title: "Bookmarked study material" });
    } catch (err) {
      toast({
        variant: "info",
        title: err instanceof ApiClientError ? err.message : "Already bookmarked",
      });
    }
  };

  const handleMarkCompleted = async () => {
    if (!materialId) return;
    try {
      const updated = await apiClient.markLearningCompleted({
        resource_type: "STUDY_MATERIAL",
        resource_id: materialId,
        active_seconds_delta: 5,
      });
      setProgress(updated);
      toast({ variant: "success", title: "Topic marked as completed" });
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to mark completed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  const handleSaveNote = async (e: FormEvent) => {
    e.preventDefault();
    if (!noteTitle.trim() || !noteContent.trim() || !material) return;
    try {
      await apiClient.createPersonalNote({
        title: noteTitle.trim(),
        content: noteContent.trim(),
        resource_type: "STUDY_MATERIAL",
        resource_id: material.id,
        topic_id: material.topic_id ?? undefined,
        selected_excerpt: selectedText || undefined,
      });
      setNoteOpen(false);
      setNoteTitle("");
      setNoteContent("");
      toast({ variant: "success", title: "Personal note saved" });
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to save note",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  const handleSubmitFeedback = async (e: FormEvent) => {
    e.preventDefault();
    if (!material || !feedbackDesc.trim()) return;
    try {
      await apiClient.submitContentFeedback({
        resource_type: "STUDY_MATERIAL",
        resource_id: material.id,
        resource_version: activeVersion?.version_number,
        feedback_category: feedbackCat,
        description: feedbackDesc.trim(),
      });
      setFeedbackOpen(false);
      setFeedbackDesc("");
      toast({ variant: "success", title: "Feedback submitted to editorial reviewers" });
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to submit feedback",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  if (loading || !material) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-9 w-64" />
        <Skeleton className="h-[540px] w-full" />
      </div>
    );
  }

  const widthClass =
    readingWidth === "narrow"
      ? "max-w-2xl"
      : readingWidth === "wide"
      ? "max-w-5xl"
      : "max-w-3xl";
  const fontClass =
    fontSize === "sm" ? "text-sm" : fontSize === "lg" ? "text-lg" : "text-base";

  const currentIdx = related.findIndex((r) => r.id === material.id);
  const nextMaterial = related[currentIdx + 1] ?? related[0] ?? null;

  return (
    <div className="space-y-4">
      {/* Sticky Reader Toolbar */}
      <div className="sticky top-14 z-20 flex flex-wrap items-center justify-between gap-2 border-b bg-background/95 py-2.5 backdrop-blur-xs">
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant="outline"
            onClick={() => navigate("/dashboard/study-materials")}
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Library
          </Button>
          {!focusMode && (
            <Button
              size="sm"
              variant="outline"
              className="lg:hidden"
              onClick={() => setMobileDrawerOpen((o) => !o)}
            >
              <PanelLeft className="h-3.5 w-3.5" />
            </Button>
          )}
          <Badge variant={progress?.progress_status === "COMPLETED" ? "success" : "accent"}>
            {progress?.progress_status ?? "IN_PROGRESS"}
          </Badge>
          {activeVersion && <Badge variant="outline">v{activeVersion.version_number}</Badge>}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2 top-2 h-3.5 w-3.5 text-muted-foreground" />
            <Input
              value={inPageQuery}
              onChange={(e) => setInPageQuery(e.target.value)}
              placeholder="Find in notes..."
              className="h-8 w-32 pl-7 text-xs"
            />
          </div>

          <select
            aria-label="Reader Language"
            value={readerLang}
            onChange={(e) => setReaderLang(e.target.value as "en" | "ta" | "both")}
            className="h-8 rounded-md border border-input bg-background px-2 text-xs"
          >
            <option value="en">English</option>
            <option value="ta">தமிழ்</option>
            <option value="both">Bilingual</option>
          </select>

          <select
            aria-label="Font Size"
            value={fontSize}
            onChange={(e) => setFontSize(e.target.value as "sm" | "base" | "lg")}
            className="h-8 rounded-md border border-input bg-background px-2 text-xs"
          >
            <option value="sm">Text: Small</option>
            <option value="base">Text: Default</option>
            <option value="lg">Text: Large</option>
          </select>

          <select
            aria-label="Reading Width"
            value={readingWidth}
            onChange={(e) => setReadingWidth(e.target.value as "narrow" | "comfortable" | "wide")}
            className="h-8 rounded-md border border-input bg-background px-2 text-xs"
          >
            <option value="narrow">Narrow</option>
            <option value="comfortable">Comfortable</option>
            <option value="wide">Wide</option>
          </select>

          <Button size="sm" variant="outline" onClick={() => setFocusMode((f) => !f)}>
            {focusMode ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
            {focusMode ? "Exit Focus" : "Focus"}
          </Button>
          <Button size="sm" variant="outline" onClick={() => void handleBookmark()}>
            <Bookmark className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              setNoteTitle(material.title_en);
              setNoteOpen(true);
            }}
          >
            <StickyNote className="h-3.5 w-3.5" />
            Note
          </Button>
          <Button size="sm" variant="outline" onClick={() => setFeedbackOpen(true)}>
            <Flag className="h-3.5 w-3.5" />
            Report
          </Button>
          <Button size="sm" variant="accent" onClick={() => void handleMarkCompleted()}>
            <CheckCircle2 className="h-3.5 w-3.5" />
            Mark Completed
          </Button>
        </div>
      </div>

      {/* Three-Panel Reader Layout */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Navigation Panel */}
        {(!focusMode || mobileDrawerOpen) && (
          <aside className={`${mobileDrawerOpen ? "block" : "hidden"} space-y-4 lg:col-span-3 lg:block`}>
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">Related Topic Materials</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1.5 text-xs">
                {related.length === 0 ? (
                  <p className="text-muted-foreground">No sibling materials under this subject yet.</p>
                ) : (
                  related.map((r) => (
                    <button
                      key={r.id}
                      type="button"
                      onClick={() => navigate(`/dashboard/study-materials/${r.id}`)}
                      className="block w-full rounded border px-2.5 py-2 text-left hover:bg-secondary/60"
                    >
                      <div className="font-medium">{r.title_en}</div>
                      <div className="text-[11px] text-muted-foreground">{r.content_type}</div>
                    </button>
                  ))
                )}
              </CardContent>
            </Card>
          </aside>
        )}

        {/* Center Reading Content */}
        <article
          onMouseUp={handleCaptureSelection}
          className={`mx-auto w-full ${widthClass} ${fontClass} ${
            focusMode ? "lg:col-span-12" : "lg:col-span-6"
          } space-y-5`}
        >
          <Card>
            <CardHeader>
              <div className="flex flex-wrap gap-2">
                <Badge variant="outline">{material.content_type}</Badge>
                <Badge variant="muted">{material.difficulty_level}</Badge>
                {activeVersion?.generation_method === "GEMINI_GROUNDED" && (
                  <Badge variant="accent">AI-Assisted · Reviewer Verified</Badge>
                )}
              </div>
              <CardTitle className="mt-2 text-2xl">{material.title_en}</CardTitle>
              {material.title_ta && (
                <CardDescription className="text-base">{material.title_ta}</CardDescription>
              )}
            </CardHeader>
            <CardContent className="space-y-6">
              {selectedText && (
                <div className="flex flex-wrap items-center gap-2 rounded-md border border-accent/30 bg-accent/5 p-3 text-xs">
                  <Highlighter className="h-4 w-4 text-accent" />
                  <span className="max-w-xs truncate font-medium">&quot;{selectedText}&quot;</span>
                  <select
                    aria-label="Highlight Color"
                    value={highlightColor}
                    onChange={(e) => setHighlightColor(e.target.value)}
                    className="h-7 rounded border bg-background px-1.5"
                  >
                    <option value="yellow">Yellow</option>
                    <option value="green">Green</option>
                    <option value="blue">Blue</option>
                    <option value="pink">Pink</option>
                  </select>
                  <Input
                    value={highlightAnnotation}
                    onChange={(e) => setHighlightAnnotation(e.target.value)}
                    placeholder="Annotation..."
                    className="h-7 w-36 text-xs"
                  />
                  <Button size="sm" variant="accent" onClick={() => void handleSaveHighlight()}>
                    Highlight
                  </Button>
                </div>
              )}

              {inPageQuery.trim() && activeVersion && (
                <div className="rounded border bg-muted/40 p-2 text-xs">
                  <Eye className="mr-1 inline h-3.5 w-3.5" />
                  Content match check for &quot;{inPageQuery}&quot;:{" "}
                  {(activeVersion.content_en || "")
                    .toLowerCase()
                    .includes(inPageQuery.toLowerCase()) ||
                  (activeVersion.content_ta || "")
                    .toLowerCase()
                    .includes(inPageQuery.toLowerCase())
                    ? "Found inside this study material."
                    : "Not present in current text."}
                </div>
              )}

              {(readerLang === "en" || readerLang === "both") && (
                <SafeRichHtml htmlContent={activeVersion?.content_en || "<p>No English body provided.</p>"} />
              )}

              {readerLang === "both" && <hr />}

              {(readerLang === "ta" || readerLang === "both") && (
                <SafeRichHtml
                  htmlContent={
                    activeVersion?.content_ta || "<p>தமிழ் உள்ளடக்கம் இன்னும் சேர்க்கப்படவில்லை.</p>"
                  }
                />
              )}

              {/* Source Citations */}
              {activeVersion && activeVersion.sources.length > 0 && (
                <div className="border-t pt-4 text-xs">
                  <h4 className="mb-2 font-semibold uppercase tracking-wide text-muted-foreground">
                    Verified Source Citations ({activeVersion.sources.length})
                  </h4>
                  <ul className="space-y-1">
                    {activeVersion.sources.map((src) => (
                      <li key={src.id} className="rounded border px-2.5 py-1.5">
                        {src.citation_label ?? "Verified TNPSC Knowledge Document"} · Page{" "}
                        {src.source_page_number ?? "-"}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Bottom Next Navigation */}
              {nextMaterial && (
                <div className="flex justify-end border-t pt-4">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => navigate(`/dashboard/study-materials/${nextMaterial.id}`)}
                  >
                    Next: {nextMaterial.title_en}
                    <ArrowRight className="ml-1 h-3.5 w-3.5" />
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>
        </article>

        {/* Right Panel: TOC, Active Progress & Highlights */}
        {!focusMode && (
          <aside className="space-y-4 lg:col-span-3">
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">Table of Contents</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-xs">
                {tocHeadings.length === 0 ? (
                  <p className="text-muted-foreground">Single-section overview.</p>
                ) : (
                  tocHeadings.map((h, i) => (
                    <div key={i} className="truncate py-0.5 text-muted-foreground">
                      • {h}
                    </div>
                  ))
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">Your Highlights ({highlights.length})</CardTitle>
              </CardHeader>
              <CardContent className="max-h-72 space-y-2 overflow-y-auto text-xs">
                {highlights.length === 0 ? (
                  <p className="text-muted-foreground">
                    Select any text inside the reader to highlight or save a personal note.
                  </p>
                ) : (
                  highlights.map((hl) => (
                    <div key={hl.id} className="rounded border p-2">
                      <div className="font-medium">&quot;{hl.selected_text}&quot;</div>
                      {hl.annotation && (
                        <div className="mt-0.5 text-muted-foreground">{hl.annotation}</div>
                      )}
                      {!hl.anchor_valid && (
                        <Badge variant="warning" className="mt-1">
                          Outdated anchor
                        </Badge>
                      )}
                      <button
                        type="button"
                        onClick={() =>
                          void apiClient
                            .deleteHighlight(hl.id)
                            .then(() => apiClient.listHighlights(materialId))
                            .then(setHighlights)
                        }
                        className="mt-1 text-[11px] text-destructive hover:underline"
                      >
                        Remove
                      </button>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </aside>
        )}
      </div>

      {/* Private Personal Note Modal */}
      <Dialog
        open={noteOpen}
        onOpenChange={setNoteOpen}
        title="Save Personal Study Note"
        description="Private strictly to your student account."
      >
        <form onSubmit={(e) => void handleSaveNote(e)} className="space-y-3 text-xs">
          {selectedText && (
            <div className="rounded border bg-muted/40 p-2 italic">
              Excerpt: &quot;{selectedText}&quot;
            </div>
          )}
          <div className="space-y-1">
            <Label htmlFor="reader-note-title">Title</Label>
            <Input
              id="reader-note-title"
              required
              value={noteTitle}
              onChange={(e) => setNoteTitle(e.target.value)}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="reader-note-body">Note Content</Label>
            <textarea
              id="reader-note-body"
              required
              rows={4}
              value={noteContent}
              onChange={(e) => setNoteContent(e.target.value)}
              className="w-full rounded-md border border-input bg-background p-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setNoteOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="accent">
              Save Note
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Content Error Report Modal */}
      <Dialog
        open={feedbackOpen}
        onOpenChange={setFeedbackOpen}
        title="Report Content Issue"
        description="Flag inaccurate explanations, Tamil translation issues, or missing citations."
      >
        <form onSubmit={(e) => void handleSubmitFeedback(e)} className="space-y-3 text-xs">
          <select
            aria-label="Issue Category"
            value={feedbackCat}
            onChange={(e) => setFeedbackCat(e.target.value)}
            className="h-9 w-full rounded-md border border-input bg-background px-2"
          >
            <option value="INCORRECT_EXPLANATION">Incorrect Explanation</option>
            <option value="TAMIL_TRANSLATION_ISSUE">Tamil Translation Issue</option>
            <option value="ENGLISH_TRANSLATION_ISSUE">English Translation Issue</option>
            <option value="OUTDATED_INFORMATION">Outdated Information</option>
            <option value="INCORRECT_FORMULA">Incorrect Formula</option>
            <option value="INCORRECT_SOURCE_REFERENCE">Incorrect Source Reference</option>
          </select>
          <textarea
            required
            rows={4}
            value={feedbackDesc}
            onChange={(e) => setFeedbackDesc(e.target.value)}
            placeholder="Describe the error or suggested correction..."
            className="w-full rounded-md border border-input bg-background p-2 text-sm"
          />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setFeedbackOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="accent">
              Submit Report
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}

