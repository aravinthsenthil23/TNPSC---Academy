import { useCallback, useEffect, useMemo, useState } from "react";
import {
  BookOpen,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  FileText,
  GraduationCap,
  Layers,
  Search,
  ShieldCheck,
} from "lucide-react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { API_BASE_URL, ApiClientError, apiClient } from "@/lib/api-client";
import type {
  ExamCategory,
  ExamSyllabusPayload,
  SourceDocument,
  SubjectItem,
  SyllabusVersionSummary,
  TopicItem,
  UnitItem,
} from "@/types";

export function SyllabusExplorerPage() {
  const { i18n } = useTranslation();
  const { user } = useAuth();
  const { toast } = useToast();
  const isTamil = i18n.language === "ta";

  const [exams, setExams] = useState<ExamCategory[]>([]);
  const [selectedExamId, setSelectedExamId] = useState<string>("");
  const [versions, setVersions] = useState<SyllabusVersionSummary[]>([]);
  const [selectedVersionId, setSelectedVersionId] = useState<string>("");
  const [syllabus, setSyllabus] = useState<ExamSyllabusPayload | null>(null);
  const [activeStageIndex, setActiveStageIndex] = useState(0);

  const [expandedSubjects, setExpandedSubjects] = useState<Record<string, boolean>>({});
  const [selectedUnit, setSelectedUnit] = useState<UnitItem | null>(null);
  const [selectedTopic, setSelectedTopic] = useState<TopicItem | null>(null);
  const [topicResources, setTopicResources] = useState<SourceDocument[]>([]);
  const [treeSearch, setTreeSearch] = useState("");

  const [loadingExams, setLoadingExams] = useState(true);
  const [loadingSyllabus, setLoadingSyllabus] = useState(false);
  const [previewDoc, setPreviewDoc] = useState<SourceDocument | null>(null);

  const loadExams = useCallback(async () => {
    setLoadingExams(true);
    try {
      const list = await apiClient.listPublishedExams();
      setExams(list);
      if (list.length > 0) {
        const userCode = user?.target_examination?.code;
        const preferred = list.find((e) => e.code === userCode) ?? list[0];
        setSelectedExamId((prev) => prev || preferred.id);
      }
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to load TNPSC examinations",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setLoadingExams(false);
    }
  }, [toast, user?.target_examination?.code]);

  useEffect(() => {
    void loadExams();
  }, [loadExams]);

  useEffect(() => {
    if (!selectedExamId) return;
    let active = true;
    setLoadingSyllabus(true);
    setSelectedUnit(null);
    setSelectedTopic(null);
    setTopicResources([]);

    void (async () => {
      try {
        const [vers, syl] = await Promise.all([
          apiClient.listExamSyllabusVersions(selectedExamId),
          apiClient.getExamSyllabus(selectedExamId),
        ]);
        if (!active) return;
        setVersions(vers);
        setSelectedVersionId(syl.version?.id ?? "");
        setSyllabus(syl);
        setActiveStageIndex(0);

        if (syl.subjects.length > 0) {
          const firstSubject = syl.subjects[0];
          setExpandedSubjects({ [firstSubject.id]: true });
          const firstUnit = firstSubject.units[0] ?? null;
          setSelectedUnit(firstUnit);
          const firstTopic = firstUnit?.topics[0] ?? null;
          setSelectedTopic(firstTopic);
        }
      } catch (err) {
        if (!active) return;
        toast({
          variant: "error",
          title: "Unable to load syllabus tree",
          description: err instanceof ApiClientError ? err.message : undefined,
        });
      } finally {
        if (active) setLoadingSyllabus(false);
      }
    })();

    return () => {
      active = false;
    };
  }, [selectedExamId, toast]);

  const handleVersionChange = async (verId: string) => {
    if (!selectedExamId || !verId) return;
    setSelectedVersionId(verId);
    setLoadingSyllabus(true);
    try {
      const syl = await apiClient.getExamSyllabus(selectedExamId, verId);
      setSyllabus(syl);
      setSelectedUnit(syl.subjects[0]?.units[0] ?? null);
      setSelectedTopic(syl.subjects[0]?.units[0]?.topics[0] ?? null);
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to switch syllabus version",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    } finally {
      setLoadingSyllabus(false);
    }
  };

  useEffect(() => {
    if (!selectedTopic) {
      setTopicResources([]);
      return;
    }
    let active = true;
    void apiClient
      .getTopicResources(selectedTopic.id)
      .then((docs) => {
        if (active) setTopicResources(docs);
      })
      .catch(() => {
        if (active) setTopicResources([]);
      });
    return () => {
      active = false;
    };
  }, [selectedTopic?.id]);

  const selectedExam = useMemo(
    () => exams.find((e) => e.id === selectedExamId) ?? null,
    [exams, selectedExamId]
  );

  const filteredSubjects = useMemo(() => {
    const raw = syllabus?.subjects ?? [];
    const q = treeSearch.trim().toLowerCase();
    if (!q) return raw;
    return raw
      .map((subj) => {
        const subjMatches =
          subj.name_en.toLowerCase().includes(q) || subj.name_ta.toLowerCase().includes(q);
        const matchingUnits = subj.units
          .map((unit) => {
            const unitMatches =
              unit.title_en.toLowerCase().includes(q) || unit.title_ta.toLowerCase().includes(q);
            const matchingTopics = unit.topics.filter(
              (t) =>
                t.title_en.toLowerCase().includes(q) ||
                t.title_ta.toLowerCase().includes(q) ||
                t.subtopics.some(
                  (st) =>
                    st.title_en.toLowerCase().includes(q) ||
                    st.title_ta.toLowerCase().includes(q)
                )
            );
            if (subjMatches || unitMatches || matchingTopics.length > 0) {
              return {
                ...unit,
                topics: unitMatches || subjMatches ? unit.topics : matchingTopics,
              };
            }
            return null;
          })
          .filter((u): u is UnitItem => u !== null);

        if (subjMatches || matchingUnits.length > 0) {
          return { ...subj, units: subjMatches ? subj.units : matchingUnits };
        }
        return null;
      })
      .filter((s): s is SubjectItem => s !== null);
  }, [syllabus?.subjects, treeSearch]);

  const toggleSubject = (id: string) => {
    setExpandedSubjects((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  if (loadingExams) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-9 w-72" />
        <div className="grid gap-4 lg:grid-cols-12">
          <Skeleton className="h-96 lg:col-span-3" />
          <Skeleton className="h-96 lg:col-span-5" />
          <Skeleton className="h-96 lg:col-span-4" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header & Exam Selector */}
      <div className="flex flex-col justify-between gap-4 border-b pb-4 lg:flex-row lg:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            {isTamil ? "TNPSC பாடத்திட்ட உலாவி" : "TNPSC Syllabus Explorer"}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {isTamil
              ? "அதிகாரப்பூர்வ TNPSC தேர்வுப் பிரிவுகள், பதிப்பு அடிப்படையிலான பாடத்திட்டம் மற்றும் சான்று ஆவணங்கள்."
              : "Explore official TNPSC examination hierarchies, syllabus versions, exam patterns, and linked verified resources."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Select TNPSC Examination"
            value={selectedExamId}
            onChange={(e) => setSelectedExamId(e.target.value)}
            className="h-9 rounded-md border border-input bg-background px-3 text-sm"
          >
            {exams.map((exam) => (
              <option key={exam.id} value={exam.id}>
                {isTamil ? exam.name_ta : exam.name_en} ({exam.code})
              </option>
            ))}
          </select>

          {versions.length > 0 && (
            <select
              aria-label="Select Syllabus Version"
              value={selectedVersionId}
              onChange={(e) => void handleVersionChange(e.target.value)}
              className="h-9 rounded-md border border-input bg-background px-3 text-sm"
            >
              {versions.map((ver) => (
                <option key={ver.id} value={ver.id}>
                  {ver.version_number} · {ver.status}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {/* Three-Panel Explorer */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Panel: Stages & Hierarchical Syllabus Tree */}
        <Card className="lg:col-span-4">
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <Layers className="h-4 w-4 text-accent" />
              {isTamil ? "பாடத்திட்ட அமைப்பு" : "Syllabus Hierarchy"}
            </CardTitle>
            <div className="relative mt-2">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
              <Input
                value={treeSearch}
                onChange={(e) => setTreeSearch(e.target.value)}
                placeholder={isTamil ? "அலகு அல்லது தலைப்பு தேடு..." : "Filter subjects, units, topics..."}
                className="h-8 pl-8 text-xs"
              />
            </div>
          </CardHeader>
          <CardContent className="max-h-[540px] space-y-2 overflow-y-auto pt-0">
            {loadingSyllabus ? (
              <div className="space-y-2">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ) : filteredSubjects.length === 0 ? (
              <div className="rounded-md border border-dashed p-6 text-center text-xs text-muted-foreground">
                No published syllabus mappings exist for this version yet. Administrators can map
                subjects, units, and topics under Exam &amp; Syllabus Catalog.
              </div>
            ) : (
              filteredSubjects.map((subject) => {
                const isExpanded = expandedSubjects[subject.id] ?? Boolean(treeSearch.trim());
                return (
                  <div key={subject.id} className="rounded-md border bg-background/50">
                    <button
                      type="button"
                      onClick={() => toggleSubject(subject.id)}
                      className="flex w-full items-center justify-between px-3 py-2 text-left text-sm font-medium hover:bg-secondary/60"
                    >
                      <span className="truncate">
                        {isTamil ? subject.name_ta : subject.name_en}
                      </span>
                      {isExpanded ? (
                        <ChevronDown className="h-4 w-4 shrink-0 text-muted-foreground" />
                      ) : (
                        <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" />
                      )}
                    </button>

                    {isExpanded && (
                      <div className="space-y-1 border-t px-2 py-2">
                        {subject.units.map((unit) => (
                          <div key={unit.id} className="space-y-1">
                            <button
                              type="button"
                              onClick={() => {
                                setSelectedUnit(unit);
                                setSelectedTopic(unit.topics[0] ?? null);
                              }}
                              className={`flex w-full items-center justify-between rounded px-2 py-1.5 text-left text-xs font-semibold ${
                                selectedUnit?.id === unit.id
                                  ? "bg-accent/15 text-accent"
                                  : "text-foreground hover:bg-secondary/60"
                              }`}
                            >
                              <span className="truncate">
                                Unit {unit.unit_number}: {isTamil ? unit.title_ta : unit.title_en}
                              </span>
                            </button>

                            <div className="ml-3 space-y-0.5 border-l pl-2">
                              {unit.topics.map((topic) => (
                                <button
                                  key={topic.id}
                                  type="button"
                                  onClick={() => {
                                    setSelectedUnit(unit);
                                    setSelectedTopic(topic);
                                  }}
                                  className={`block w-full rounded px-2 py-1 text-left text-xs ${
                                    selectedTopic?.id === topic.id
                                      ? "bg-primary text-primary-foreground dark:bg-accent"
                                      : "text-muted-foreground hover:bg-secondary/50 hover:text-foreground"
                                  }`}
                                >
                                  {isTamil ? topic.title_ta : topic.title_en}
                                </button>
                              ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>

        {/* Center Panel: Topic & Bilingual Detail + Verified Resources */}
        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <BookOpen className="h-4 w-4 text-accent" />
              {selectedTopic
                ? isTamil
                  ? selectedTopic.title_ta
                  : selectedTopic.title_en
                : isTamil
                ? "தலைப்பைத் தேர்ந்தெடுக்கவும்"
                : "Select a Syllabus Topic"}
            </CardTitle>
            {selectedTopic && (
              <CardDescription className="text-xs">
                {isTamil ? selectedTopic.title_en : selectedTopic.title_ta}
              </CardDescription>
            )}
          </CardHeader>
          <CardContent className="space-y-4">
            {selectedTopic ? (
              <>
                {selectedUnit && (
                  <div className="rounded-md bg-muted/50 p-3 text-xs">
                    <span className="font-semibold">Unit {selectedUnit.unit_number}:</span>{" "}
                    {isTamil ? selectedUnit.title_ta : selectedUnit.title_en}
                    <div className="mt-1 text-muted-foreground">
                      {isTamil ? selectedUnit.title_en : selectedUnit.title_ta}
                    </div>
                  </div>
                )}

                <div className="flex flex-wrap gap-2">
                  {selectedTopic.indicative_question_count != null && (
                    <Badge variant="accent">
                      ~{selectedTopic.indicative_question_count} Indicative Questions
                    </Badge>
                  )}
                  {selectedTopic.source_page_number != null && (
                    <Badge variant="outline">
                      Source Page {selectedTopic.source_page_number}
                    </Badge>
                  )}
                </div>

                {(selectedTopic.description_en || selectedTopic.description_ta) && (
                  <div className="space-y-1 text-sm">
                    <p>{selectedTopic.description_en}</p>
                    {selectedTopic.description_ta && (
                      <p className="text-muted-foreground">{selectedTopic.description_ta}</p>
                    )}
                  </div>
                )}

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Subtopics ({selectedTopic.subtopics.length})
                  </h3>
                  {selectedTopic.subtopics.length === 0 ? (
                    <p className="mt-1 text-xs text-muted-foreground">
                      No granular subtopics recorded under this topic.
                    </p>
                  ) : (
                    <ul className="mt-2 space-y-1.5">
                      {selectedTopic.subtopics.map((st) => (
                        <li key={st.id} className="rounded-md border px-3 py-2 text-xs">
                          <div className="font-medium">{isTamil ? st.title_ta : st.title_en}</div>
                          <div className="text-muted-foreground">
                            {isTamil ? st.title_en : st.title_ta}
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Linked Verified Documents ({topicResources.length})
                  </h3>
                  {topicResources.length === 0 ? (
                    <p className="mt-1 text-xs text-muted-foreground">
                      No published official PDFs or study documents are linked to this topic yet.
                    </p>
                  ) : (
                    <div className="mt-2 space-y-2">
                      {topicResources.map((doc) => (
                        <div
                          key={doc.id}
                          className="flex items-center justify-between gap-2 rounded-md border p-2.5 text-xs"
                        >
                          <div className="min-w-0">
                            <div className="truncate font-medium">{doc.title}</div>
                            <div className="text-muted-foreground">
                              {doc.document_type} · {doc.original_language.toUpperCase()} ·{" "}
                              {doc.source_authority}
                            </div>
                          </div>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => setPreviewDoc(doc)}
                          >
                            <FileText className="h-3.5 w-3.5" />
                            View
                          </Button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </>
            ) : (
              <p className="text-sm text-muted-foreground">
                Choose a unit or topic from the syllabus tree to inspect bilingual descriptions,
                subtopics, indicative weightage, and linked official documents.
              </p>
            )}
          </CardContent>
        </Card>

        {/* Right Panel: Examination Classification, Posts (e.g. VAO), Stages & Paper Pattern */}
        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <GraduationCap className="h-4 w-4 text-accent" />
              {selectedExam ? (isTamil ? selectedExam.name_ta : selectedExam.name_en) : "Examination"}
            </CardTitle>
            {selectedExam && (
              <CardDescription className="text-xs">
                {selectedExam.classification} ·{" "}
                <Badge variant="success" className="ml-1">
                  {selectedExam.status}
                </Badge>
              </CardDescription>
            )}
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            {syllabus?.version && (
              <div className="rounded-md border border-accent/20 bg-accent/5 p-3">
                <div className="flex items-center justify-between gap-2 font-semibold">
                  <span>{syllabus.version.version_number}</span>
                  <Badge
                    variant={
                      syllabus.version.status === "PUBLISHED" ? "success" : "warning"
                    }
                  >
                    {syllabus.version.status === "PUBLISHED"
                      ? "Current Published"
                      : syllabus.version.status}
                  </Badge>
                </div>
                <div className="mt-1 text-muted-foreground">
                  {isTamil ? syllabus.version.title_ta : syllabus.version.title_en}
                </div>
                {syllabus.version.notification_reference && (
                  <div className="mt-1 font-mono text-[11px]">
                    Notification: {syllabus.version.notification_reference}
                  </div>
                )}
              </div>
            )}

            {selectedExam && (
              <>
                {selectedExam.posts.length > 0 && (
                  <div>
                    <h4 className="font-semibold uppercase tracking-wide text-muted-foreground">
                      Official Posts Under This Examination ({selectedExam.posts.length})
                    </h4>
                    <ul className="mt-1.5 space-y-1">
                      {selectedExam.posts.map((post) => (
                        <li key={post.id} className="rounded border px-2.5 py-1.5">
                          <div className="font-medium">
                            {isTamil ? post.post_name_ta : post.post_name_en}
                          </div>
                          {post.notification_reference && (
                            <div className="text-[11px] text-muted-foreground">
                              Ref: {post.notification_reference}
                            </div>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {selectedExam.educational_qualification && (
                  <div>
                    <h4 className="font-semibold uppercase tracking-wide text-muted-foreground">
                      Educational Qualification
                    </h4>
                    <p className="mt-1 leading-relaxed">{selectedExam.educational_qualification}</p>
                  </div>
                )}

                {selectedExam.age_criteria && (
                  <div>
                    <h4 className="font-semibold uppercase tracking-wide text-muted-foreground">
                      Age &amp; Eligibility Criteria
                    </h4>
                    <p className="mt-1 leading-relaxed">{selectedExam.age_criteria}</p>
                  </div>
                )}

                {selectedExam.official_source_url && (
                  <div className="flex items-center justify-between rounded-md border p-2.5">
                    <span className="flex items-center gap-1.5 font-medium">
                      <ShieldCheck className="h-3.5 w-3.5 text-success" />
                      Official TNPSC Source
                    </span>
                    <a
                      href={selectedExam.official_source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-accent hover:underline"
                    >
                      tnpsc.gov.in <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                )}
              </>
            )}

            {syllabus && syllabus.stages.length > 0 && (
              <div>
                <h4 className="font-semibold uppercase tracking-wide text-muted-foreground">
                  Examination Pattern &amp; Stages
                </h4>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {syllabus.stages.map((st, idx) => (
                    <Button
                      key={st.id}
                      size="sm"
                      variant={idx === activeStageIndex ? "accent" : "outline"}
                      onClick={() => setActiveStageIndex(idx)}
                      className="h-7 px-2.5 text-xs"
                    >
                      {isTamil ? st.name_ta : st.name_en}
                    </Button>
                  ))}
                </div>
                {syllabus.stages[activeStageIndex] && (
                  <div className="mt-2 space-y-2">
                    {syllabus.stages[activeStageIndex].papers.map((paper) => (
                      <div key={paper.id} className="rounded border p-2.5">
                        <div className="flex items-center justify-between gap-2 font-medium">
                          <span>
                            {isTamil ? paper.paper_name_ta : paper.paper_name_en} (
                            {paper.paper_code})
                          </span>
                          {paper.is_eligibility_paper && (
                            <Badge variant="warning">Eligibility</Badge>
                          )}
                        </div>
                        <div className="mt-1 text-muted-foreground">
                          {paper.paper_type}
                          {paper.question_count ? ` · ${paper.question_count} Qs` : ""}
                          {paper.total_marks ? ` · ${paper.total_marks} Marks` : ""}
                          {paper.duration_minutes ? ` · ${paper.duration_minutes} mins` : ""}
                        </div>
                        {paper.examination_standard && (
                          <div className="mt-1 text-[11px] text-muted-foreground">
                            Standard: {paper.examination_standard}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Authorized Published Document Preview Dialog */}
      <Dialog
        open={Boolean(previewDoc)}
        onOpenChange={(open) => {
          if (!open) setPreviewDoc(null);
        }}
        title={previewDoc?.title ?? "Document Preview"}
        description={
          previewDoc
            ? `${previewDoc.document_type} · ${previewDoc.source_authority} · ${previewDoc.original_language.toUpperCase()}`
            : undefined
        }
        className="max-w-4xl"
      >
        {previewDoc && (
          <div className="space-y-3">
            <iframe
              title={previewDoc.title}
              src={`${API_BASE_URL}/knowledge/documents/${previewDoc.id}/preview`}
              className="h-[65vh] w-full rounded border bg-background"
            />
            <div className="flex justify-end">
              <a
                href={`${API_BASE_URL}/knowledge/documents/${previewDoc.id}/preview`}
                target="_blank"
                rel="noreferrer"
                className="text-xs font-medium text-accent hover:underline"
              >
                Open document in new tab
              </a>
            </div>
          </div>
        )}
      </Dialog>
    </div>
  );
}
