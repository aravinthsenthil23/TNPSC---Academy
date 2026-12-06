import { useCallback, useEffect, useState, type DragEvent, type FormEvent } from "react";
import {
  Activity,
  Archive,
  BarChart2,
  CheckCircle2,
  Download,
  ExternalLink,
  Eye,
  FileUp,
  FolderOpen,
  Globe,
  Link2,
  Play,
  RefreshCw,
  Search,
  Upload,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { API_BASE_URL, ApiClientError, apiClient } from "@/lib/api-client";
import { AdminKnowledgeDashboardPage } from "@/pages/admin/AdminKnowledgeDashboardPage";
import type { ExamCategory, IngestionJob, KnowledgeSource, SourceDocument, SubjectItem } from "@/types";

export function KnowledgeDocumentWorkspacePage({
  basePath = "/admin",
}: {
  basePath?: "/admin" | "/content-studio";
}) {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { toast } = useToast();

  const isExamAdmin =
    user?.roles.includes("ADMIN") ||
    user?.roles.includes("SUPER_ADMIN") ||
    user?.permissions.includes("MANAGE_EXAMS");

  const [tab, setTab] = useState<"library" | "analytics" | "sources" | "jobs">("library");
  const [exams, setExams] = useState<ExamCategory[]>([]);
  const [subjects, setSubjects] = useState<SubjectItem[]>([]);

  // Document Library state
  const [docs, setDocs] = useState<SourceDocument[]>([]);
  const [totalDocs, setTotalDocs] = useState(0);
  const [search, setSearch] = useState("");
  const [filterType, setFilterType] = useState("");
  const [filterExamId, setFilterExamId] = useState("");
  const [filterLang, setFilterLang] = useState("");
  const [filterVerification, setFilterVerification] = useState("");
  const [filterPublication, setFilterPublication] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [offset, setOffset] = useState(0);
  const limit = 20;
  const [selectedIds, setSelectedIds] = useState<Record<string, boolean>>({});
  const [loadingDocs, setLoadingDocs] = useState(false);

  // Upload & Import URL form
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [dragOver, setDragOver] = useState(false);
  const [uploadTitle, setUploadTitle] = useState("");
  const [uploadType, setUploadType] = useState("OFFICIAL_SYLLABUS");
  const [uploadAuthority, setUploadAuthority] = useState("OFFICIAL_TNPSC");
  const [uploadLanguage, setUploadLanguage] = useState("en");
  const [uploadExamId, setUploadExamId] = useState("");
  const [uploadSubjectId, setUploadSubjectId] = useState("");
  const [uploadYear, setUploadYear] = useState("");
  const [uploadNotif, setUploadNotif] = useState("");
  const [uploading, setUploading] = useState(false);

  const [importUrl, setImportUrl] = useState("");
  const [importTitle, setImportTitle] = useState("");
  const [importing, setImporting] = useState(false);

  // Sources & Jobs
  const [sources, setSources] = useState<KnowledgeSource[]>([]);
  const [syncingSourceId, setSyncingSourceId] = useState<string | null>(null);
  const [newSourceName, setNewSourceName] = useState("");
  const [newSourceUrl, setNewSourceUrl] = useState("");
  const [newSourceDomain, setNewSourceDomain] = useState("www.tnpsc.gov.in");
  const [jobs, setJobs] = useState<IngestionJob[]>([]);

  const loadLookups = useCallback(async () => {
    try {
      const [ex, sub] = await Promise.all([
        apiClient.adminListExams(),
        apiClient.adminListSubjects(),
      ]);
      setExams(ex);
      setSubjects(sub);
    } catch {
      // handled gracefully
    }
  }, []);

  const loadDocuments = useCallback(async () => {
    setLoadingDocs(true);
    try {
      const res = await apiClient.adminListDocuments({
        search: search.trim() || undefined,
        document_type: filterType || undefined,
        exam_category_id: filterExamId || undefined,
        language: filterLang || undefined,
        verification_status: filterVerification || undefined,
        publication_status: filterPublication || undefined,
        sort_by: sortBy,
        sort_dir: sortDir,
        limit,
        offset,
      });
      setDocs(res.items);
      setTotalDocs(res.total);
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to load document library",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setLoadingDocs(false);
    }
  }, [
    filterExamId,
    filterLang,
    filterPublication,
    filterType,
    filterVerification,
    offset,
    search,
    sortBy,
    sortDir,
    toast,
  ]);

  const loadSources = useCallback(async () => {
    try {
      setSources(await apiClient.adminListSources());
    } catch {
      setSources([]);
    }
  }, []);

  const loadJobs = useCallback(async () => {
    try {
      setJobs(await apiClient.adminListJobs());
    } catch {
      setJobs([]);
    }
  }, []);

  useEffect(() => {
    void loadLookups();
  }, [loadLookups]);

  useEffect(() => {
    if (tab === "library") void loadDocuments();
    if (tab === "sources") void loadSources();
    if (tab === "jobs") void loadJobs();
  }, [loadDocuments, loadJobs, loadSources, tab]);

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragOver(false);
    const files = Array.from(e.dataTransfer.files);
    if (files.length > 0) setSelectedFiles(files);
  };

  const handleUploadSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (selectedFiles.length === 0) {
      toast({ variant: "info", title: "Select at least one file to upload." });
      return;
    }
    setUploading(true);
    let succeeded = 0;
    try {
      for (const file of selectedFiles) {
        const fd = new FormData();
        fd.append("file", file);
        const derivedTitle =
          selectedFiles.length === 1 && uploadTitle.trim()
            ? uploadTitle.trim()
            : file.name.replace(/\.[^.]+$/, "");
        fd.append("title", derivedTitle);
        fd.append("document_type", uploadType);
        fd.append("source_authority", uploadAuthority);
        fd.append("original_language", uploadLanguage);
        if (uploadExamId) fd.append("exam_category_id", uploadExamId);
        if (uploadSubjectId) fd.append("subject_id", uploadSubjectId);
        if (uploadYear) fd.append("examination_year", uploadYear);
        if (uploadNotif) fd.append("notification_number", uploadNotif);
        fd.append("process_immediately", "true");

        await apiClient.adminUploadDocument(fd);
        succeeded += 1;
      }
      toast({
        variant: "success",
        title: `Uploaded & queued ${succeeded} document(s)`,
      });
      setSelectedFiles([]);
      setUploadTitle("");
      await loadDocuments();
    } catch (err) {
      toast({
        variant: "error",
        title: "Upload failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setUploading(false);
    }
  };

  const handleImportUrl = async (e: FormEvent) => {
    e.preventDefault();
    if (!importUrl.trim() || !importTitle.trim()) return;
    setImporting(true);
    try {
      await apiClient.adminImportDocumentUrl({
        url: importUrl.trim(),
        title: importTitle.trim(),
        document_type: uploadType,
        exam_category_id: uploadExamId || undefined,
        subject_id: uploadSubjectId || undefined,
        process_immediately: true,
      });
      setImportUrl("");
      setImportTitle("");
      toast({ variant: "success", title: "Official document imported and queued" });
      await loadDocuments();
    } catch (err) {
      toast({
        variant: "error",
        title: "URL import blocked or failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setImporting(false);
    }
  };

  const handleBulkAction = async (action: "approve" | "archive") => {
    const ids = Object.entries(selectedIds)
      .filter(([, checked]) => checked)
      .map(([id]) => id);
    if (ids.length === 0) return;

    try {
      for (const id of ids) {
        if (action === "approve") await apiClient.adminApproveDocument(id);
        else await apiClient.adminArchiveDocument(id);
      }
      setSelectedIds({});
      toast({ variant: "success", title: `Applied ${action} to ${ids.length} document(s)` });
      await loadDocuments();
    } catch (err) {
      toast({
        variant: "error",
        title: "Bulk operation failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  const handleSyncSource = async (id: string) => {
    setSyncingSourceId(id);
    try {
      const res = await apiClient.adminSyncSource(id);
      toast({
        variant: res.failed_count > 0 && res.downloaded_count === 0 ? "error" : "success",
        title: `Source sync: ${res.status}`,
        description: `Discovered ${res.discovered_count} · Downloaded ${res.downloaded_count} · Duplicates ${res.skipped_duplicate_count} · Failed ${res.failed_count}`,
      });
      await loadSources();
    } catch (err) {
      toast({
        variant: "error",
        title: "Source synchronization failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setSyncingSourceId(null);
    }
  };

  const handleAddSource = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await apiClient.adminCreateSource({
        source_name: newSourceName.trim(),
        source_url: newSourceUrl.trim(),
        allowed_domain: newSourceDomain.trim(),
      });
      setNewSourceName("");
      setNewSourceUrl("");
      toast({ variant: "success", title: "Knowledge source added" });
      await loadSources();
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to add source",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  const examLookup = Object.fromEntries(exams.map((e) => [e.id, e.code]));
  const selectedCount = Object.values(selectedIds).filter(Boolean).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Knowledge Base &amp; Document Library
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Upload, extract (PyMuPDF + Tamil/English Tesseract OCR), index, review, and publish
            official TNPSC documents.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant={tab === "library" ? "accent" : "outline"}
            onClick={() => setTab("library")}
          >
            <FolderOpen className="h-3.5 w-3.5" />
            Document Library
          </Button>
          <Button
            size="sm"
            variant={tab === "analytics" ? "accent" : "outline"}
            onClick={() => setTab("analytics")}
          >
            <BarChart2 className="h-3.5 w-3.5" />
            KB Analytics
          </Button>
          <Button
            size="sm"
            variant={tab === "sources" ? "accent" : "outline"}
            onClick={() => setTab("sources")}
          >
            <Link2 className="h-3.5 w-3.5" />
            Official Sources
          </Button>
          <Button
            size="sm"
            variant={tab === "jobs" ? "accent" : "outline"}
            onClick={() => setTab("jobs")}
          >
            <Activity className="h-3.5 w-3.5" />
            Ingestion Jobs
          </Button>
        </div>
      </div>

      {tab === "analytics" && <AdminKnowledgeDashboardPage />}

      {tab === "library" && (
        <div className="space-y-6">
          {/* Upload & URL Import Panel */}
          <div className="grid gap-6 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <FileUp className="h-4 w-4 text-accent" />
                  Upload Knowledge Documents (PDF, DOCX, XLSX, CSV, TXT, MD, PNG/JPG)
                </CardTitle>
                <CardDescription>
                  Supports drag-and-drop multi-file uploads into private MinIO storage with SHA-256
                  deduplication.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={(e) => void handleUploadSubmit(e)} className="space-y-4">
                  <div
                    onDragOver={(e) => {
                      e.preventDefault();
                      setDragOver(true);
                    }}
                    onDragLeave={() => setDragOver(false)}
                    onDrop={handleDrop}
                    className={`rounded-lg border-2 border-dashed p-5 text-center transition-colors ${
                      dragOver ? "border-accent bg-accent/5" : "border-border"
                    }`}
                  >
                    <Upload className="mx-auto h-6 w-6 text-muted-foreground" />
                    <p className="mt-2 text-xs text-muted-foreground">
                      Drag and drop files here, or browse below
                    </p>
                    <input
                      type="file"
                      multiple
                      aria-label="Upload knowledge files"
                      onChange={(e) => setSelectedFiles(Array.from(e.target.files ?? []))}
                      className="mt-2 text-xs"
                    />
                    {selectedFiles.length > 0 && (
                      <div className="mt-2 text-xs font-medium text-accent">
                        {selectedFiles.length} file(s) selected:{" "}
                        {selectedFiles.map((f) => f.name).join(", ")}
                      </div>
                    )}
                  </div>

                  <div className="grid gap-3 sm:grid-cols-3">
                    <div className="space-y-1">
                      <Label htmlFor="up-title">Document Title (single upload)</Label>
                      <Input
                        id="up-title"
                        value={uploadTitle}
                        onChange={(e) => setUploadTitle(e.target.value)}
                        placeholder="Auto-filled from filename if blank"
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="up-type">Category</Label>
                      <select
                        id="up-type"
                        value={uploadType}
                        onChange={(e) => setUploadType(e.target.value)}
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
                      <Label htmlFor="up-lang">Language</Label>
                      <select
                        id="up-lang"
                        value={uploadLanguage}
                        onChange={(e) => setUploadLanguage(e.target.value)}
                        className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                      >
                        <option value="en">English (en)</option>
                        <option value="ta">Tamil (ta)</option>
                        <option value="both">Bilingual (both)</option>
                      </select>
                    </div>
                  </div>

                  <div className="grid gap-3 sm:grid-cols-4">
                    <div className="space-y-1">
                      <Label htmlFor="up-auth">Source Authority</Label>
                      <select
                        id="up-auth"
                        value={uploadAuthority}
                        onChange={(e) => setUploadAuthority(e.target.value)}
                        className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                      >
                        <option value="OFFICIAL_TNPSC">OFFICIAL_TNPSC</option>
                        <option value="SAMACHEER_KALVI">SAMACHEER_KALVI</option>
                        <option value="GOVERNMENT_PUBLICATION">GOVERNMENT_PUBLICATION</option>
                        <option value="INTERNAL_EXPERT_NOTE">INTERNAL_EXPERT_NOTE</option>
                      </select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="up-exam">Exam Track</Label>
                      <select
                        id="up-exam"
                        value={uploadExamId}
                        onChange={(e) => setUploadExamId(e.target.value)}
                        className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                      >
                        <option value="">Optional Exam</option>
                        {exams.map((ex) => (
                          <option key={ex.id} value={ex.id}>
                            {ex.code}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="up-subj">Subject</Label>
                      <select
                        id="up-subj"
                        value={uploadSubjectId}
                        onChange={(e) => setUploadSubjectId(e.target.value)}
                        className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                      >
                        <option value="">Optional Subject</option>
                        {subjects.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name_en}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="up-year">Year / Notification</Label>
                      <div className="flex gap-1">
                        <Input
                          id="up-year"
                          placeholder="Year"
                          value={uploadYear}
                          onChange={(e) => setUploadYear(e.target.value)}
                        />
                        <Input
                          aria-label="Notification number"
                          placeholder="Notif"
                          value={uploadNotif}
                          onChange={(e) => setUploadNotif(e.target.value)}
                        />
                      </div>
                    </div>
                  </div>

                  <Button type="submit" variant="accent" size="sm" disabled={uploading}>
                    <Upload className="h-3.5 w-3.5" />
                    {uploading ? "Uploading & Ingesting..." : "Upload & Start Ingestion"}
                  </Button>
                </form>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Globe className="h-4 w-4 text-accent" />
                  Import Approved Official URL
                </CardTitle>
                <CardDescription className="text-xs">
                  Enforces SSRF validation and domain allowlisting (`tnpsc.gov.in`, `tnschools.gov.in`,
                  `tn.gov.in`).
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={(e) => void handleImportUrl(e)} className="space-y-3 text-xs">
                  <div className="space-y-1">
                    <Label htmlFor="imp-url">Official URL</Label>
                    <Input
                      id="imp-url"
                      required
                      value={importUrl}
                      onChange={(e) => setImportUrl(e.target.value)}
                      placeholder="https://www.tnpsc.gov.in/..."
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="imp-title">Document Title</Label>
                    <Input
                      id="imp-title"
                      required
                      value={importTitle}
                      onChange={(e) => setImportTitle(e.target.value)}
                      placeholder="Official Group II Syllabus"
                    />
                  </div>
                  <Button type="submit" variant="outline" size="sm" disabled={importing}>
                    {importing ? "Importing..." : "Fetch & Queue URL"}
                  </Button>
                </form>
              </CardContent>
            </Card>
          </div>

          {/* Filters, Bulk Actions & 12-Column Library Table */}
          <Card>
            <CardHeader className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="text-base">
                  Knowledge Documents ({totalDocs})
                </CardTitle>
                <div className="flex flex-wrap gap-2">
                  {selectedCount > 0 && (
                    <>
                      <Button
                        size="sm"
                        variant="accent"
                        onClick={() => void handleBulkAction("approve")}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Approve Selected ({selectedCount})
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => void handleBulkAction("archive")}
                      >
                        <Archive className="h-3.5 w-3.5" />
                        Archive Selected
                      </Button>
                    </>
                  )}
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      window.open(`${API_BASE_URL}/admin/knowledge/documents/export`, "_blank")
                    }
                  >
                    <Download className="h-3.5 w-3.5" />
                    Export CSV
                  </Button>
                </div>
              </div>

              <div className="grid gap-2 sm:grid-cols-2 md:grid-cols-7">
                <div className="relative md:col-span-2">
                  <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
                  <Input
                    value={search}
                    onChange={(e) => {
                      setSearch(e.target.value);
                      setOffset(0);
                    }}
                    placeholder="Search title, notification, SHA-256..."
                    className="h-8 pl-8 text-xs"
                  />
                </div>
                <select
                  aria-label="Filter Exam"
                  value={filterExamId}
                  onChange={(e) => {
                    setFilterExamId(e.target.value);
                    setOffset(0);
                  }}
                  className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                >
                  <option value="">All Exams</option>
                  {exams.map((ex) => (
                    <option key={ex.id} value={ex.id}>
                      {ex.code}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Filter Category"
                  value={filterType}
                  onChange={(e) => {
                    setFilterType(e.target.value);
                    setOffset(0);
                  }}
                  className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                >
                  <option value="">All Categories</option>
                  <option value="OFFICIAL_SYLLABUS">Syllabus</option>
                  <option value="OFFICIAL_NOTIFICATION">Notification</option>
                  <option value="PREVIOUS_YEAR_QUESTION_PAPER">PYQ Paper</option>
                  <option value="TEXTBOOK_SAMACHEER">Textbook</option>
                </select>
                <select
                  aria-label="Filter Language"
                  value={filterLang}
                  onChange={(e) => {
                    setFilterLang(e.target.value);
                    setOffset(0);
                  }}
                  className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                >
                  <option value="">All Lang</option>
                  <option value="en">EN</option>
                  <option value="ta">TA</option>
                  <option value="both">Both</option>
                </select>
                <select
                  aria-label="Filter Verification"
                  value={filterVerification}
                  onChange={(e) => {
                    setFilterVerification(e.target.value);
                    setOffset(0);
                  }}
                  className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                >
                  <option value="">Verification: All</option>
                  <option value="PENDING_REVIEW">Pending Review</option>
                  <option value="VERIFIED">Verified</option>
                  <option value="REJECTED">Rejected</option>
                </select>
                <select
                  aria-label="Filter Publication"
                  value={filterPublication}
                  onChange={(e) => {
                    setFilterPublication(e.target.value);
                    setOffset(0);
                  }}
                  className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                >
                  <option value="">Publication: All</option>
                  <option value="DRAFT">Draft</option>
                  <option value="PUBLISHED">Published</option>
                  <option value="ARCHIVED">Archived</option>
                </select>
              </div>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="w-8">
                      <input
                        type="checkbox"
                        aria-label="Select all documents"
                        checked={docs.length > 0 && docs.every((d) => selectedIds[d.id])}
                        onChange={(e) => {
                          const next: Record<string, boolean> = {};
                          docs.forEach((d) => {
                            next[d.id] = e.target.checked;
                          });
                          setSelectedIds(next);
                        }}
                      />
                    </TableHead>
                    <TableHead>
                      <button
                        type="button"
                        onClick={() => {
                          setSortBy("title");
                          setSortDir((d) => (d === "asc" ? "desc" : "asc"));
                        }}
                        className="font-semibold hover:underline"
                      >
                        Title
                      </button>
                    </TableHead>
                    <TableHead>Category</TableHead>
                    <TableHead>Exam</TableHead>
                    <TableHead>Lang</TableHead>
                    <TableHead>Authority</TableHead>
                    <TableHead>Year</TableHead>
                    <TableHead>Processing</TableHead>
                    <TableHead>Verification</TableHead>
                    <TableHead>Publication</TableHead>
                    <TableHead>OCR</TableHead>
                    <TableHead className="text-right">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {docs.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={12} className="py-8 text-center text-xs text-muted-foreground">
                        {loadingDocs ? "Loading documents..." : "No knowledge documents match filters."}
                      </TableCell>
                    </TableRow>
                  ) : (
                    docs.map((doc) => (
                      <TableRow key={doc.id}>
                        <TableCell>
                          <input
                            type="checkbox"
                            aria-label={`Select ${doc.title}`}
                            checked={Boolean(selectedIds[doc.id])}
                            onChange={(e) =>
                              setSelectedIds((prev) => ({ ...prev, [doc.id]: e.target.checked }))
                            }
                          />
                        </TableCell>
                        <TableCell className="max-w-[220px] truncate text-xs font-medium">
                          {doc.title}
                        </TableCell>
                        <TableCell className="text-xs">{doc.document_type}</TableCell>
                        <TableCell className="text-xs">
                          {doc.exam_category_id ? examLookup[doc.exam_category_id] ?? "-" : "-"}
                        </TableCell>
                        <TableCell className="text-xs uppercase">{doc.original_language}</TableCell>
                        <TableCell className="text-xs">{doc.source_authority}</TableCell>
                        <TableCell className="text-xs">{doc.examination_year ?? "-"}</TableCell>
                        <TableCell>
                          <Badge
                            variant={
                              doc.processing_status === "READY_FOR_REVIEW" ||
                              doc.processing_status === "PUBLISHED"
                                ? "success"
                                : doc.processing_status === "FAILED"
                                ? "destructive"
                                : "warning"
                            }
                          >
                            {doc.processing_status}
                          </Badge>
                        </TableCell>
                        <TableCell>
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
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant={doc.publication_status === "PUBLISHED" ? "success" : "muted"}
                          >
                            {doc.publication_status}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-xs">
                          {doc.ocr_avg_confidence != null
                            ? `${doc.ocr_avg_confidence.toFixed(0)}%`
                            : "-"}
                        </TableCell>
                        <TableCell className="text-right">
                          <div className="flex justify-end gap-1">
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                navigate(`${basePath}/study-materials/${doc.id}/review`)
                              }
                            >
                              <Eye className="h-3.5 w-3.5" />
                              Review
                            </Button>
                            {isExamAdmin &&
                              doc.verification_status === "VERIFIED" &&
                              doc.publication_status !== "PUBLISHED" && (
                                <Button
                                  size="sm"
                                  variant="accent"
                                  onClick={() =>
                                    void apiClient
                                      .adminPublishDocument(doc.id)
                                      .then(() => loadDocuments())
                                  }
                                >
                                  Publish
                                </Button>
                              )}
                          </div>
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>

              {totalDocs > limit && (
                <div className="mt-4 flex items-center justify-between text-xs text-muted-foreground">
                  <span>
                    Showing {offset + 1}–{Math.min(offset + limit, totalDocs)} of {totalDocs}
                  </span>
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={offset === 0}
                      onClick={() => setOffset(Math.max(0, offset - limit))}
                    >
                      Previous
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={offset + limit >= totalDocs}
                      onClick={() => setOffset(offset + limit)}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "sources" && (
        <div className="space-y-6">
          {isExamAdmin && (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Register Official Source Endpoint</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={(e) => void handleAddSource(e)} className="grid gap-3 sm:grid-cols-4">
                  <Input
                    required
                    placeholder="Source Name"
                    value={newSourceName}
                    onChange={(e) => setNewSourceName(e.target.value)}
                  />
                  <Input
                    required
                    placeholder="https://www.tnpsc.gov.in/..."
                    value={newSourceUrl}
                    onChange={(e) => setNewSourceUrl(e.target.value)}
                  />
                  <Input
                    required
                    placeholder="Allowed domain (e.g. tnpsc.gov.in)"
                    value={newSourceDomain}
                    onChange={(e) => setNewSourceDomain(e.target.value)}
                  />
                  <Button type="submit" variant="accent" size="sm">
                    Add Source
                  </Button>
                </form>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Official TNPSC Source Registry ({sources.length})</CardTitle>
              <CardDescription>
                Controlled synchronization validates domains, enforces SSRF protections, and checks
                SHA-256 checksums before creating draft documents.
              </CardDescription>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Source Name</TableHead>
                    <TableHead>Domain</TableHead>
                    <TableHead>URL</TableHead>
                    <TableHead>Authority</TableHead>
                    <TableHead>Last Synced</TableHead>
                    <TableHead>Last Summary</TableHead>
                    <TableHead className="text-right">Action</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {sources.map((src) => (
                    <TableRow key={src.id}>
                      <TableCell className="text-xs font-medium">{src.source_name}</TableCell>
                      <TableCell className="font-mono text-xs">{src.allowed_domain}</TableCell>
                      <TableCell className="max-w-[220px] truncate text-xs">
                        <a
                          href={src.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-accent hover:underline"
                        >
                          {src.source_url} <ExternalLink className="h-3 w-3 shrink-0" />
                        </a>
                      </TableCell>
                      <TableCell>
                        <Badge variant="outline">{src.source_authority}</Badge>
                      </TableCell>
                      <TableCell className="text-xs">
                        {src.last_synced_at
                          ? new Date(src.last_synced_at).toLocaleString()
                          : "Never"}
                      </TableCell>
                      <TableCell className="text-xs">
                        {src.last_sync_summary
                          ? JSON.stringify(src.last_sync_summary)
                          : "-"}
                      </TableCell>
                      <TableCell className="text-right">
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={syncingSourceId === src.id}
                          onClick={() => void handleSyncSource(src.id)}
                        >
                          <Play className="h-3.5 w-3.5" />
                          {syncingSourceId === src.id ? "Syncing..." : "Sync Now"}
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "jobs" && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base">Ingestion Job Queue ({jobs.length})</CardTitle>
              <CardDescription>
                Tracks extraction, conditional Tamil/English OCR, chunking, AI enrichment, and
                pgvector embeddings.
              </CardDescription>
            </div>
            <Button size="sm" variant="outline" onClick={() => void loadJobs()}>
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </Button>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Job ID</TableHead>
                  <TableHead>Type</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Step</TableHead>
                  <TableHead>Progress</TableHead>
                  <TableHead>Pages</TableHead>
                  <TableHead>Chunks</TableHead>
                  <TableHead>Vectors</TableHead>
                  <TableHead>Retries</TableHead>
                  <TableHead className="text-right">Controls</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {jobs.map((job) => (
                  <TableRow key={job.id}>
                    <TableCell className="font-mono text-xs">{job.id.slice(0, 8)}</TableCell>
                    <TableCell className="text-xs">{job.job_type}</TableCell>
                    <TableCell>
                      <Badge
                        variant={
                          job.status === "READY_FOR_REVIEW" || job.status === "PUBLISHED"
                            ? "success"
                            : job.status === "FAILED"
                            ? "destructive"
                            : "warning"
                        }
                      >
                        {job.status}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-xs">{job.current_step}</TableCell>
                    <TableCell className="text-xs">{job.progress_percentage}%</TableCell>
                    <TableCell className="text-xs">
                      {job.processed_pages}/{job.total_pages}
                    </TableCell>
                    <TableCell className="text-xs">{job.generated_chunks}</TableCell>
                    <TableCell className="text-xs">{job.generated_embeddings}</TableCell>
                    <TableCell className="text-xs">{job.retry_count}</TableCell>
                    <TableCell className="text-right">
                      <div className="flex justify-end gap-1">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            void apiClient.adminRetryJob(job.id).then(() => loadJobs())
                          }
                        >
                          Retry
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            void apiClient.adminCancelJob(job.id).then(() => loadJobs())
                          }
                        >
                          Cancel
                        </Button>
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
