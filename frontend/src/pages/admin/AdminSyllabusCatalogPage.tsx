import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Archive,
  CheckCircle2,
  GitCompare,
  Globe,
  GraduationCap,
  Layers,
  Plus,
} from "lucide-react";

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
import { ApiClientError, apiClient } from "@/lib/api-client";
import type {
  AdminSyllabusVersionDetail,
  ExamCategory,
  SubjectItem,
  SyllabusDiffResponse,
  SyllabusVersionSummary,
} from "@/types";

export function AdminSyllabusCatalogPage() {
  const { user } = useAuth();
  const { toast } = useToast();

  const isExamAdmin =
    user?.roles.includes("ADMIN") ||
    user?.roles.includes("SUPER_ADMIN") ||
    user?.permissions.includes("MANAGE_EXAMS");

  const [tab, setTab] = useState<"catalog" | "syllabus" | "compare">("catalog");

  const [exams, setExams] = useState<ExamCategory[]>([]);
  const [subjects, setSubjects] = useState<SubjectItem[]>([]);
  const [versions, setVersions] = useState<SyllabusVersionSummary[]>([]);
  const [selectedExamId, setSelectedExamId] = useState<string>("");
  const [selectedVersionId, setSelectedVersionId] = useState<string>("");
  const [versionDetail, setVersionDetail] = useState<AdminSyllabusVersionDetail | null>(null);

  // Create Exam Category form
  const [examCode, setExamCode] = useState("");
  const [examNameEn, setExamNameEn] = useState("");
  const [examNameTa, setExamNameTa] = useState("");
  const [examClass, setExamClass] = useState("Combined Civil Services");
  const [examUrl, setExamUrl] = useState("https://www.tnpsc.gov.in/");
  const [examQualification, setExamQualification] = useState("");

  // Add Post form (e.g. VAO under Group IV)
  const [postExamId, setPostExamId] = useState("");
  const [postNameEn, setPostNameEn] = useState("");
  const [postNameTa, setPostNameTa] = useState("");
  const [postRef, setPostRef] = useState("");

  // Create Syllabus Version
  const [verNum, setVerNum] = useState("");
  const [verTitleEn, setVerTitleEn] = useState("");
  const [verTitleTa, setVerTitleTa] = useState("");
  const [verYear, setVerYear] = useState("2025");

  // Add Subject / Unit / Topic / Mapping
  const [subjCode, setSubjCode] = useState("");
  const [subjEn, setSubjEn] = useState("");
  const [subjTa, setSubjTa] = useState("");
  const [unitSubjectId, setUnitSubjectId] = useState("");
  const [unitNum, setUnitNum] = useState("1");
  const [unitEn, setUnitEn] = useState("");
  const [unitTa, setUnitTa] = useState("");
  const [topicUnitId, setTopicUnitId] = useState("");
  const [topicEn, setTopicEn] = useState("");
  const [topicTa, setTopicTa] = useState("");

  // Mapping
  const [mapSubjectId, setMapSubjectId] = useState("");
  const [mapUnitId, setMapUnitId] = useState("");
  const [mapTopicId, setMapTopicId] = useState("");
  const [mapQCount, setMapQCount] = useState("");

  // Add Stage & Paper
  const [stageType, setStageType] = useState("PRELIMINARY");
  const [stageEn, setStageEn] = useState("Preliminary Examination");
  const [stageTa, setStageTa] = useState("முதல்நிலைத் தேர்வு");
  const [paperStageId, setPaperStageId] = useState("");
  const [paperCode, setPaperCode] = useState("");
  const [paperEn, setPaperEn] = useState("");
  const [paperTa, setPaperTa] = useState("");
  const [paperQCount, setPaperQCount] = useState("200");
  const [paperMarks, setPaperMarks] = useState("300");

  // Compare Versions
  const [baseVerId, setBaseVerId] = useState("");
  const [targetVerId, setTargetVerId] = useState("");
  const [diff, setDiff] = useState<SyllabusDiffResponse | null>(null);

  const loadCatalog = useCallback(async () => {
    try {
      const [exList, subjList, verList] = await Promise.all([
        apiClient.adminListExams(),
        apiClient.adminListSubjects(),
        apiClient.adminListSyllabusVersions(),
      ]);
      setExams(exList);
      setSubjects(subjList);
      setVersions(verList);

      if (exList.length > 0 && !selectedExamId) {
        setSelectedExamId(exList[0].id);
        setPostExamId(exList[0].id);
      }
      if (subjList.length > 0 && !unitSubjectId) {
        setUnitSubjectId(subjList[0].id);
        setMapSubjectId(subjList[0].id);
      }
      if (verList.length > 0 && !selectedVersionId) {
        setSelectedVersionId(verList[0].id);
        setBaseVerId(verList[0].id);
        setTargetVerId(verList[Math.min(1, verList.length - 1)].id);
      }
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to load catalog data",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  }, [selectedExamId, selectedVersionId, toast, unitSubjectId]);

  useEffect(() => {
    void loadCatalog();
  }, [loadCatalog]);

  const loadVersionDetail = useCallback(async (verId: string) => {
    if (!verId) {
      setVersionDetail(null);
      return;
    }
    try {
      const det = await apiClient.adminGetSyllabusVersion(verId);
      setVersionDetail(det);
      if (det.stages.length > 0) setPaperStageId(det.stages[0].id);
    } catch {
      setVersionDetail(null);
    }
  }, []);

  useEffect(() => {
    if (selectedVersionId) void loadVersionDetail(selectedVersionId);
  }, [loadVersionDetail, selectedVersionId]);

  const selectedSubjectForUnit = useMemo(
    () => subjects.find((s) => s.id === mapSubjectId) ?? null,
    [mapSubjectId, subjects]
  );

  const selectedUnitForTopic = useMemo(
    () => selectedSubjectForUnit?.units.find((u) => u.id === mapUnitId) ?? null,
    [mapUnitId, selectedSubjectForUnit]
  );

  const unitOptionsForTopicForm = useMemo(
    () => subjects.find((s) => s.id === unitSubjectId)?.units ?? [],
    [subjects, unitSubjectId]
  );

  const handleCreateExam = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await apiClient.adminCreateExam({
        code: examCode.trim(),
        name_en: examNameEn.trim(),
        name_ta: examNameTa.trim(),
        classification: examClass.trim(),
        official_source_url: examUrl.trim() || undefined,
        educational_qualification: examQualification.trim() || undefined,
        status: "PUBLISHED",
      });
      setExamCode("");
      setExamNameEn("");
      setExamNameTa("");
      toast({ variant: "success", title: "Examination category created" });
      await loadCatalog();
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to create examination",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  const handleAddPost = async (e: FormEvent) => {
    e.preventDefault();
    if (!postExamId) return;
    try {
      await apiClient.adminAddExamPost(postExamId, {
        post_name_en: postNameEn.trim(),
        post_name_ta: postNameTa.trim(),
        notification_reference: postRef.trim() || undefined,
      });
      setPostNameEn("");
      setPostNameTa("");
      setPostRef("");
      toast({ variant: "success", title: "Post attached to examination" });
      await loadCatalog();
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to add post",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  const handleCreateVersion = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedExamId) return;
    try {
      const created = await apiClient.adminCreateSyllabusVersion({
        exam_category_id: selectedExamId,
        version_number: verNum.trim(),
        title_en: verTitleEn.trim(),
        title_ta: verTitleTa.trim(),
        applicable_year: verYear ? Number(verYear) : undefined,
      });
      setVerNum("");
      setVerTitleEn("");
      setVerTitleTa("");
      setSelectedVersionId(created.id);
      toast({ variant: "success", title: "Draft syllabus version created" });
      await loadCatalog();
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to create syllabus version",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  const handleCompare = async () => {
    if (!baseVerId || !targetVerId) return;
    try {
      const res = await apiClient.adminCompareSyllabusVersions(baseVerId, targetVerId);
      setDiff(res);
    } catch (err) {
      toast({
        variant: "error",
        title: "Comparison failed",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            TNPSC Examination Catalog &amp; Syllabus Architecture
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage official TNPSC categories, hierarchical versioned syllabi, paper patterns, and
            version comparisons.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant={tab === "catalog" ? "accent" : "outline"}
            onClick={() => setTab("catalog")}
          >
            <GraduationCap className="h-3.5 w-3.5" />
            Exam Catalog &amp; Posts
          </Button>
          <Button
            size="sm"
            variant={tab === "syllabus" ? "accent" : "outline"}
            onClick={() => setTab("syllabus")}
          >
            <Layers className="h-3.5 w-3.5" />
            Syllabus Versions &amp; Tree
          </Button>
          <Button
            size="sm"
            variant={tab === "compare" ? "accent" : "outline"}
            onClick={() => setTab("compare")}
          >
            <GitCompare className="h-3.5 w-3.5" />
            Compare Versions
          </Button>
        </div>
      </div>

      {tab === "catalog" && (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle className="text-base">
                  TNPSC Examination Categories ({exams.length})
                </CardTitle>
                <CardDescription>
                  Includes Group I, II, IIA, IV (with VAO mapped cleanly as a post under Group IV),
                  CTSE, I-B/I-C, VII, VIII, and Departmental exams.
                </CardDescription>
              </CardHeader>
              <CardContent className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Code</TableHead>
                      <TableHead>English Title</TableHead>
                      <TableHead>Tamil Title</TableHead>
                      <TableHead>Posts</TableHead>
                      <TableHead>Status</TableHead>
                      {isExamAdmin && <TableHead className="text-right">Action</TableHead>}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {exams.map((ex) => (
                      <TableRow key={ex.id}>
                        <TableCell className="font-mono text-xs">{ex.code}</TableCell>
                        <TableCell className="text-xs font-medium">{ex.name_en}</TableCell>
                        <TableCell className="text-xs">{ex.name_ta}</TableCell>
                        <TableCell className="text-xs">
                          {ex.posts.map((p) => p.post_name_en).join(", ") || "-"}
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant={
                              ex.status === "PUBLISHED"
                                ? "success"
                                : ex.status === "ARCHIVED"
                                ? "muted"
                                : "warning"
                            }
                          >
                            {ex.status}
                          </Badge>
                        </TableCell>
                        {isExamAdmin && (
                          <TableCell className="text-right">
                            <div className="flex justify-end gap-1">
                              {ex.status !== "PUBLISHED" && (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() =>
                                    void apiClient
                                      .adminUpdateExam(ex.id, { status: "PUBLISHED" })
                                      .then(() => loadCatalog())
                                  }
                                >
                                  Publish
                                </Button>
                              )}
                              {ex.status !== "ARCHIVED" && (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() =>
                                    void apiClient.adminArchiveExam(ex.id).then(() => loadCatalog())
                                  }
                                >
                                  <Archive className="h-3.5 w-3.5" />
                                </Button>
                              )}
                            </div>
                          </TableCell>
                        )}
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>

            {isExamAdmin && (
              <div className="space-y-6">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Add Examination Category</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={(e) => void handleCreateExam(e)} className="space-y-2.5 text-xs">
                      <Input
                        required
                        placeholder="Code (e.g. GROUP_3A)"
                        value={examCode}
                        onChange={(e) => setExamCode(e.target.value)}
                      />
                      <Input
                        required
                        placeholder="English Name"
                        value={examNameEn}
                        onChange={(e) => setExamNameEn(e.target.value)}
                      />
                      <Input
                        required
                        placeholder="Tamil Name"
                        value={examNameTa}
                        onChange={(e) => setExamNameTa(e.target.value)}
                      />
                      <Input
                        required
                        placeholder="Official Classification"
                        value={examClass}
                        onChange={(e) => setExamClass(e.target.value)}
                      />
                      <Input
                        placeholder="Educational Qualification"
                        value={examQualification}
                        onChange={(e) => setExamQualification(e.target.value)}
                      />
                      <Input
                        placeholder="Official URL"
                        value={examUrl}
                        onChange={(e) => setExamUrl(e.target.value)}
                      />
                      <Button type="submit" variant="accent" size="sm" className="w-full">
                        <Plus className="h-3.5 w-3.5" />
                        Create Exam Category
                      </Button>
                    </form>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Attach Post to Examination</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={(e) => void handleAddPost(e)} className="space-y-2.5 text-xs">
                      <select
                        aria-label="Exam for post"
                        value={postExamId}
                        onChange={(e) => setPostExamId(e.target.value)}
                        className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                      >
                        {exams.map((ex) => (
                          <option key={ex.id} value={ex.id}>
                            {ex.code} - {ex.name_en}
                          </option>
                        ))}
                      </select>
                      <Input
                        required
                        placeholder="Post Name (English)"
                        value={postNameEn}
                        onChange={(e) => setPostNameEn(e.target.value)}
                      />
                      <Input
                        required
                        placeholder="Post Name (Tamil)"
                        value={postNameTa}
                        onChange={(e) => setPostNameTa(e.target.value)}
                      />
                      <Input
                        placeholder="Notification Reference (optional)"
                        value={postRef}
                        onChange={(e) => setPostRef(e.target.value)}
                      />
                      <Button type="submit" variant="outline" size="sm" className="w-full">
                        Add Post
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "syllabus" && (
        <div className="space-y-6">
          {/* Version selector & creation */}
          <div className="grid gap-6 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="text-base">Syllabus Versions</CardTitle>
                  <CardDescription>
                    Published versions become immutable audit snapshots.
                  </CardDescription>
                </div>
                <select
                  aria-label="Filter Exam"
                  value={selectedExamId}
                  onChange={(e) => setSelectedExamId(e.target.value)}
                  className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                >
                  {exams.map((ex) => (
                    <option key={ex.id} value={ex.id}>
                      {ex.code} - {ex.name_en}
                    </option>
                  ))}
                </select>
              </CardHeader>
              <CardContent className="space-y-3">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Version</TableHead>
                      <TableHead>Title</TableHead>
                      <TableHead>Year</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {versions
                      .filter((v) => !selectedExamId || v.exam_category_id === selectedExamId)
                      .map((v) => (
                        <TableRow key={v.id}>
                          <TableCell className="font-mono text-xs">{v.version_number}</TableCell>
                          <TableCell className="text-xs font-medium">{v.title_en}</TableCell>
                          <TableCell className="text-xs">{v.applicable_year ?? "-"}</TableCell>
                          <TableCell>
                            <Badge
                              variant={
                                v.status === "PUBLISHED"
                                  ? "success"
                                  : v.status === "SUPERSEDED"
                                  ? "muted"
                                  : "warning"
                              }
                            >
                              {v.status}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-right">
                            <div className="flex justify-end gap-1">
                              <Button
                                size="sm"
                                variant={selectedVersionId === v.id ? "accent" : "outline"}
                                onClick={() => setSelectedVersionId(v.id)}
                              >
                                Inspect
                              </Button>
                              {v.verification_status !== "VERIFIED" && (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() =>
                                    void apiClient
                                      .adminReviewSyllabusVersion(v.id)
                                      .then(() => loadCatalog())
                                  }
                                >
                                  <CheckCircle2 className="h-3.5 w-3.5" />
                                </Button>
                              )}
                              {isExamAdmin && v.status !== "PUBLISHED" && (
                                <Button
                                  size="sm"
                                  variant="default"
                                  onClick={() =>
                                    void apiClient
                                      .adminPublishSyllabusVersion(v.id)
                                      .then(() => {
                                        toast({ variant: "success", title: "Syllabus published" });
                                        return loadCatalog();
                                      })
                                      .catch((err) =>
                                        toast({
                                          variant: "error",
                                          title: "Publish failed",
                                          description:
                                            err instanceof ApiClientError ? err.message : undefined,
                                        })
                                      )
                                  }
                                >
                                  <Globe className="h-3.5 w-3.5" />
                                  Publish
                                </Button>
                              )}
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">New Draft Syllabus Version</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={(e) => void handleCreateVersion(e)} className="space-y-2.5 text-xs">
                  <Input
                    required
                    placeholder="Version (e.g. v2025.1)"
                    value={verNum}
                    onChange={(e) => setVerNum(e.target.value)}
                  />
                  <Input
                    required
                    placeholder="Title (English)"
                    value={verTitleEn}
                    onChange={(e) => setVerTitleEn(e.target.value)}
                  />
                  <Input
                    required
                    placeholder="Title (Tamil)"
                    value={verTitleTa}
                    onChange={(e) => setVerTitleTa(e.target.value)}
                  />
                  <Input
                    placeholder="Applicable Year"
                    value={verYear}
                    onChange={(e) => setVerYear(e.target.value)}
                  />
                  <Button type="submit" variant="accent" size="sm" className="w-full">
                    Create Draft Version
                  </Button>
                </form>
              </CardContent>
            </Card>
          </div>

          {/* Hierarchy Authoring: Subjects -> Units -> Topics & Mappings */}
          <div className="grid gap-6 lg:grid-cols-3">
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">1. Create Subject / Unit / Topic</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void apiClient
                      .adminCreateSubject({
                        subject_code: subjCode.trim(),
                        name_en: subjEn.trim(),
                        name_ta: subjTa.trim(),
                      })
                      .then(() => {
                        setSubjCode("");
                        setSubjEn("");
                        setSubjTa("");
                        toast({ variant: "success", title: "Subject created" });
                        return loadCatalog();
                      });
                  }}
                  className="space-y-2 border-b pb-3"
                >
                  <Label>New Subject</Label>
                  <div className="flex gap-1.5">
                    <Input
                      required
                      placeholder="Code"
                      value={subjCode}
                      onChange={(e) => setSubjCode(e.target.value)}
                    />
                    <Input
                      required
                      placeholder="Name EN"
                      value={subjEn}
                      onChange={(e) => setSubjEn(e.target.value)}
                    />
                    <Input
                      required
                      placeholder="Name TA"
                      value={subjTa}
                      onChange={(e) => setSubjTa(e.target.value)}
                    />
                  </div>
                  <Button type="submit" size="sm" variant="outline">
                    Add Subject
                  </Button>
                </form>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!unitSubjectId) return;
                    void apiClient
                      .adminCreateUnit(unitSubjectId, {
                        unit_number: Number(unitNum || 1),
                        title_en: unitEn.trim(),
                        title_ta: unitTa.trim(),
                      })
                      .then(() => {
                        setUnitEn("");
                        setUnitTa("");
                        toast({ variant: "success", title: "Unit added" });
                        return loadCatalog();
                      });
                  }}
                  className="space-y-2 border-b pb-3"
                >
                  <Label>Add Unit to Subject</Label>
                  <select
                    aria-label="Unit parent subject"
                    value={unitSubjectId}
                    onChange={(e) => setUnitSubjectId(e.target.value)}
                    className="h-8 w-full rounded border bg-background px-2"
                  >
                    {subjects.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name_en}
                      </option>
                    ))}
                  </select>
                  <div className="flex gap-1.5">
                    <Input
                      className="w-16"
                      type="number"
                      value={unitNum}
                      onChange={(e) => setUnitNum(e.target.value)}
                    />
                    <Input
                      required
                      placeholder="Unit EN"
                      value={unitEn}
                      onChange={(e) => setUnitEn(e.target.value)}
                    />
                    <Input
                      required
                      placeholder="Unit TA"
                      value={unitTa}
                      onChange={(e) => setUnitTa(e.target.value)}
                    />
                  </div>
                  <Button type="submit" size="sm" variant="outline">
                    Add Unit
                  </Button>
                </form>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!topicUnitId) return;
                    void apiClient
                      .adminCreateTopic(topicUnitId, {
                        title_en: topicEn.trim(),
                        title_ta: topicTa.trim(),
                      })
                      .then(() => {
                        setTopicEn("");
                        setTopicTa("");
                        toast({ variant: "success", title: "Topic added" });
                        return loadCatalog();
                      });
                  }}
                  className="space-y-2"
                >
                  <Label>Add Topic to Unit</Label>
                  <select
                    aria-label="Topic parent unit"
                    value={topicUnitId}
                    onChange={(e) => setTopicUnitId(e.target.value)}
                    className="h-8 w-full rounded border bg-background px-2"
                  >
                    <option value="">Select Unit...</option>
                    {unitOptionsForTopicForm.map((u) => (
                      <option key={u.id} value={u.id}>
                        Unit {u.unit_number}: {u.title_en}
                      </option>
                    ))}
                  </select>
                  <Input
                    required
                    placeholder="Topic EN"
                    value={topicEn}
                    onChange={(e) => setTopicEn(e.target.value)}
                  />
                  <Input
                    required
                    placeholder="Topic TA"
                    value={topicTa}
                    onChange={(e) => setTopicTa(e.target.value)}
                  />
                  <Button type="submit" size="sm" variant="outline">
                    Add Topic
                  </Button>
                </form>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm">2. Map Content to Selected Version</CardTitle>
                <CardDescription className="text-xs">
                  Version: {versionDetail?.version.version_number ?? "Select version"}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!selectedVersionId || !mapSubjectId) return;
                    void apiClient
                      .adminAddSyllabusMapping(selectedVersionId, {
                        subject_id: mapSubjectId,
                        unit_id: mapUnitId || undefined,
                        topic_id: mapTopicId || undefined,
                        indicative_question_count: mapQCount ? Number(mapQCount) : undefined,
                      })
                      .then(() => {
                        toast({ variant: "success", title: "Topic mapped to syllabus version" });
                        return loadVersionDetail(selectedVersionId);
                      })
                      .catch((err) =>
                        toast({
                          variant: "error",
                          title: "Mapping failed",
                          description: err instanceof ApiClientError ? err.message : undefined,
                        })
                      );
                  }}
                  className="space-y-2 border-b pb-3"
                >
                  <select
                    aria-label="Map Subject"
                    value={mapSubjectId}
                    onChange={(e) => {
                      setMapSubjectId(e.target.value);
                      setMapUnitId("");
                      setMapTopicId("");
                    }}
                    className="h-8 w-full rounded border bg-background px-2"
                  >
                    <option value="">Select Subject...</option>
                    {subjects.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name_en}
                      </option>
                    ))}
                  </select>
                  <select
                    aria-label="Map Unit"
                    value={mapUnitId}
                    onChange={(e) => {
                      setMapUnitId(e.target.value);
                      setMapTopicId("");
                    }}
                    className="h-8 w-full rounded border bg-background px-2"
                  >
                    <option value="">Optional Unit...</option>
                    {(selectedSubjectForUnit?.units ?? []).map((u) => (
                      <option key={u.id} value={u.id}>
                        Unit {u.unit_number}: {u.title_en}
                      </option>
                    ))}
                  </select>
                  <select
                    aria-label="Map Topic"
                    value={mapTopicId}
                    onChange={(e) => setMapTopicId(e.target.value)}
                    className="h-8 w-full rounded border bg-background px-2"
                  >
                    <option value="">Optional Topic...</option>
                    {(selectedUnitForTopic?.topics ?? []).map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.title_en}
                      </option>
                    ))}
                  </select>
                  <Input
                    type="number"
                    placeholder="Indicative Question Count (optional)"
                    value={mapQCount}
                    onChange={(e) => setMapQCount(e.target.value)}
                  />
                  <Button type="submit" size="sm" variant="accent" className="w-full">
                    Attach Mapping to Draft Version
                  </Button>
                </form>

                {/* Add Stage & Paper */}
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!selectedVersionId) return;
                    void apiClient
                      .adminCreateStage(selectedVersionId, {
                        stage_type: stageType,
                        name_en: stageEn.trim(),
                        name_ta: stageTa.trim(),
                      })
                      .then(() => {
                        toast({ variant: "success", title: "Exam stage added" });
                        return loadVersionDetail(selectedVersionId);
                      });
                  }}
                  className="space-y-2 border-b pb-3"
                >
                  <Label>Add Exam Stage</Label>
                  <select
                    aria-label="Stage Type"
                    value={stageType}
                    onChange={(e) => setStageType(e.target.value)}
                    className="h-8 w-full rounded border bg-background px-2"
                  >
                    <option value="PRELIMINARY">PRELIMINARY</option>
                    <option value="MAIN">MAIN</option>
                    <option value="ORAL_TEST">ORAL_TEST</option>
                    <option value="SINGLE_STAGE">SINGLE_STAGE</option>
                  </select>
                  <div className="flex gap-1.5">
                    <Input value={stageEn} onChange={(e) => setStageEn(e.target.value)} />
                    <Input value={stageTa} onChange={(e) => setStageTa(e.target.value)} />
                  </div>
                  <Button type="submit" size="sm" variant="outline">
                    Add Stage
                  </Button>
                </form>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!paperStageId) return;
                    void apiClient
                      .adminCreatePaper(paperStageId, {
                        paper_code: paperCode.trim(),
                        paper_name_en: paperEn.trim(),
                        paper_name_ta: paperTa.trim(),
                        question_count: Number(paperQCount || 200),
                        total_marks: Number(paperMarks || 300),
                      })
                      .then(() => {
                        setPaperCode("");
                        setPaperEn("");
                        setPaperTa("");
                        toast({ variant: "success", title: "Paper pattern added" });
                        return loadVersionDetail(selectedVersionId);
                      });
                  }}
                  className="space-y-2"
                >
                  <Label>Add Paper Pattern Rule</Label>
                  <select
                    aria-label="Paper Stage"
                    value={paperStageId}
                    onChange={(e) => setPaperStageId(e.target.value)}
                    className="h-8 w-full rounded border bg-background px-2"
                  >
                    {(versionDetail?.stages ?? []).map((st) => (
                      <option key={st.id} value={st.id}>
                        {st.name_en}
                      </option>
                    ))}
                  </select>
                  <Input
                    required
                    placeholder="Paper Code (e.g. GS_PRELIM)"
                    value={paperCode}
                    onChange={(e) => setPaperCode(e.target.value)}
                  />
                  <Input
                    required
                    placeholder="Paper Name EN"
                    value={paperEn}
                    onChange={(e) => setPaperEn(e.target.value)}
                  />
                  <Input
                    required
                    placeholder="Paper Name TA"
                    value={paperTa}
                    onChange={(e) => setPaperTa(e.target.value)}
                  />
                  <div className="flex gap-1.5">
                    <Input
                      placeholder="Questions"
                      value={paperQCount}
                      onChange={(e) => setPaperQCount(e.target.value)}
                    />
                    <Input
                      placeholder="Marks"
                      value={paperMarks}
                      onChange={(e) => setPaperMarks(e.target.value)}
                    />
                  </div>
                  <Button type="submit" size="sm" variant="outline">
                    Add Paper
                  </Button>
                </form>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm">3. Selected Version Snapshot</CardTitle>
              </CardHeader>
              <CardContent className="max-h-[540px] space-y-3 overflow-y-auto text-xs">
                {!versionDetail ? (
                  <p className="text-muted-foreground">Select a syllabus version to inspect.</p>
                ) : (
                  <>
                    <div>
                      <strong>Stages ({versionDetail.stages.length})</strong>
                      {versionDetail.stages.map((st) => (
                        <div key={st.id} className="mt-1 rounded border p-2">
                          <div className="font-medium">
                            {st.name_en} ({st.stage_type})
                          </div>
                          {st.papers.map((p) => (
                            <div key={p.id} className="text-muted-foreground">
                              • {p.paper_name_en} ({p.question_count ?? "-"} Qs /{" "}
                              {p.total_marks ?? "-"} marks)
                            </div>
                          ))}
                        </div>
                      ))}
                    </div>
                    <div>
                      <strong>Mappings ({versionDetail.mappings.length})</strong>
                      {versionDetail.mappings.map((m) => (
                        <div key={m.id} className="mt-1 rounded border p-2">
                          <div>{m.snapshot_title_en ?? "Mapped Node"}</div>
                          <div className="text-muted-foreground">
                            Questions: {m.indicative_question_count ?? "-"} · Order{" "}
                            {m.display_order}
                          </div>
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {tab === "compare" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Syllabus Version Comparison Diff</CardTitle>
            <CardDescription>
              Compare any two versions to audit added, removed, or modified syllabus units and
              indicative question counts.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap items-end gap-3">
              <div className="space-y-1">
                <Label>Base Version</Label>
                <select
                  aria-label="Base Version"
                  value={baseVerId}
                  onChange={(e) => setBaseVerId(e.target.value)}
                  className="h-9 rounded-md border border-input bg-background px-3 text-sm"
                >
                  {versions.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.version_number} · {v.title_en}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <Label>Target Version</Label>
                <select
                  aria-label="Target Version"
                  value={targetVerId}
                  onChange={(e) => setTargetVerId(e.target.value)}
                  className="h-9 rounded-md border border-input bg-background px-3 text-sm"
                >
                  {versions.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.version_number} · {v.title_en}
                    </option>
                  ))}
                </select>
              </div>
              <Button variant="accent" size="sm" onClick={() => void handleCompare()}>
                <GitCompare className="h-3.5 w-3.5" />
                Compare Versions
              </Button>
            </div>

            {diff && (
              <div className="grid gap-4 md:grid-cols-3">
                <div className="rounded-md border p-3 text-xs">
                  <div className="mb-2 font-semibold text-success">
                    Added ({diff.added.length})
                  </div>
                  {diff.added.length === 0 ? (
                    <p className="text-muted-foreground">No additions.</p>
                  ) : (
                    diff.added.map((a, idx) => (
                      <div key={idx} className="mb-1 rounded bg-success/10 p-1.5">
                        {a.label}
                      </div>
                    ))
                  )}
                </div>

                <div className="rounded-md border p-3 text-xs">
                  <div className="mb-2 font-semibold text-destructive">
                    Removed ({diff.removed.length})
                  </div>
                  {diff.removed.length === 0 ? (
                    <p className="text-muted-foreground">No removals.</p>
                  ) : (
                    diff.removed.map((r, idx) => (
                      <div key={idx} className="mb-1 rounded bg-destructive/10 p-1.5">
                        {r.label}
                      </div>
                    ))
                  )}
                </div>

                <div className="rounded-md border p-3 text-xs">
                  <div className="mb-2 font-semibold text-accent">
                    Modified ({diff.modified.length})
                  </div>
                  {diff.modified.length === 0 ? (
                    <p className="text-muted-foreground">No weightage or title modifications.</p>
                  ) : (
                    diff.modified.map((m, idx) => (
                      <div key={idx} className="mb-1 rounded bg-accent/10 p-1.5">
                        <div>{m.label}</div>
                        <div className="text-muted-foreground">
                          Questions: {m.previous_question_count ?? "-"} -&gt;{" "}
                          {m.new_question_count ?? "-"}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
