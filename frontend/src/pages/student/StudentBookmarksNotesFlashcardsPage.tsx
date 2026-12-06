import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Bookmark,
  CheckCircle2,
  Download,
  Pin,
  Printer,
  RotateCcw,
  Shuffle,
  Sparkles,
  StickyNote,
  Trash2,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useToast } from "@/contexts/ToastContext";
import { ApiClientError, apiClient } from "@/lib/api-client";
import type { BookmarkItem, FlashcardDeck, PersonalNote, StudyMaterialSummary } from "@/types";

export function StudentBookmarksNotesFlashcardsPage() {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [tab, setTab] = useState<"bookmarks" | "notes" | "flashcards" | "revision">("bookmarks");

  // Bookmarks
  const [bookmarks, setBookmarks] = useState<BookmarkItem[]>([]);

  // Private Notes
  const [notes, setNotes] = useState<PersonalNote[]>([]);
  const [noteSearch, setNoteSearch] = useState("");
  const [noteTitle, setNoteTitle] = useState("");
  const [noteCollection, setNoteCollection] = useState("General");
  const [noteTags, setNoteTags] = useState("");
  const [noteContent, setNoteContent] = useState("");

  // Flashcards
  const [decks, setDecks] = useState<FlashcardDeck[]>([]);
  const [activeDeck, setActiveDeck] = useState<FlashcardDeck | null>(null);
  const [cardIndex, setCardIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);

  // Quick Revision
  const [revisions, setRevisions] = useState<StudyMaterialSummary[]>([]);

  const loadAll = useCallback(async () => {
    try {
      const [bms, ns, ds, revs] = await Promise.all([
        apiClient.listBookmarks(),
        apiClient.listPersonalNotes(noteSearch || undefined),
        apiClient.listPublishedFlashcardDecks(),
        apiClient.listRevisionMaterials(),
      ]);
      setBookmarks(bms);
      setNotes(ns);
      setDecks(ds);
      setRevisions(revs);
      if (ds.length > 0 && !activeDeck) setActiveDeck(ds[0]);
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to load study workspace",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  }, [activeDeck, noteSearch, toast]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleCreateNote = async (e: FormEvent) => {
    e.preventDefault();
    if (!noteTitle.trim() || !noteContent.trim()) return;
    try {
      await apiClient.createPersonalNote({
        title: noteTitle.trim(),
        content: noteContent.trim(),
        collection_name: noteCollection.trim() || "General",
        tags: noteTags
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
      });
      setNoteTitle("");
      setNoteContent("");
      setNoteTags("");
      toast({ variant: "success", title: "Personal note saved" });
      await loadAll();
    } catch (err) {
      toast({
        variant: "error",
        title: "Failed to save personal note",
        description: err instanceof ApiClientError ? err.message : undefined,
      });
    }
  };

  const handleExportNotes = () => {
    const md = notes
      .map(
        (n) =>
          `# ${n.title}\nCollection: ${n.collection_name}\nTags: ${(n.tags ?? []).join(", ")}\n\n${n.content}\n`
      )
      .join("\n---\n\n");
    const blob = new Blob([md], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "tnpsc_personal_notes.md";
    a.click();
    URL.revokeObjectURL(url);
  };

  const cards = activeDeck?.cards ?? [];
  const currentCard = cards[cardIndex] ?? null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Bookmarks, Private Notes, Flashcards &amp; Quick Revision
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Your private TNPSC revision hub. Personal notes and bookmarks are isolated strictly to
            your account.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant={tab === "bookmarks" ? "accent" : "outline"}
            onClick={() => setTab("bookmarks")}
          >
            <Bookmark className="h-3.5 w-3.5" />
            Bookmarks ({bookmarks.length})
          </Button>
          <Button
            size="sm"
            variant={tab === "notes" ? "accent" : "outline"}
            onClick={() => setTab("notes")}
          >
            <StickyNote className="h-3.5 w-3.5" />
            Personal Notes ({notes.length})
          </Button>
          <Button
            size="sm"
            variant={tab === "flashcards" ? "accent" : "outline"}
            onClick={() => setTab("flashcards")}
          >
            <Sparkles className="h-3.5 w-3.5" />
            Flashcards ({decks.length})
          </Button>
          <Button
            size="sm"
            variant={tab === "revision" ? "accent" : "outline"}
            onClick={() => setTab("revision")}
          >
            Quick Revision ({revisions.length})
          </Button>
        </div>
      </div>

      {tab === "bookmarks" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Saved Bookmarks ({bookmarks.length})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {bookmarks.length === 0 ? (
              <p className="text-muted-foreground">
                No bookmarks saved yet. Bookmark study materials, question papers, or PDF pages.
              </p>
            ) : (
              bookmarks.map((bm) => (
                <div
                  key={bm.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded border p-3"
                >
                  <div>
                    <div className="font-semibold">{bm.title_snapshot ?? bm.resource_id}</div>
                    <Badge variant="outline" className="mt-1">
                      {bm.resource_type}
                    </Badge>
                  </div>
                  <div className="flex gap-2">
                    {bm.resource_type === "STUDY_MATERIAL" && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => navigate(`/dashboard/study-materials/${bm.resource_id}`)}
                      >
                        Open
                      </Button>
                    )}
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        void apiClient
                          .deleteBookmark(bm.id)
                          .then(() => loadAll())
                      }
                    >
                      <Trash2 className="h-3.5 w-3.5 text-destructive" />
                    </Button>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}

      {tab === "notes" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Create Private Note</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={(e) => void handleCreateNote(e)} className="space-y-3 text-xs">
                <div className="space-y-1">
                  <Label htmlFor="pn-title">Title</Label>
                  <Input
                    id="pn-title"
                    required
                    value={noteTitle}
                    onChange={(e) => setNoteTitle(e.target.value)}
                  />
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  <div className="space-y-1">
                    <Label htmlFor="pn-col">Collection</Label>
                    <Input
                      id="pn-col"
                      value={noteCollection}
                      onChange={(e) => setNoteCollection(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="pn-tags">Tags (comma separated)</Label>
                    <Input
                      id="pn-tags"
                      value={noteTags}
                      onChange={(e) => setNoteTags(e.target.value)}
                    />
                  </div>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="pn-body">Content</Label>
                  <textarea
                    id="pn-body"
                    required
                    rows={5}
                    value={noteContent}
                    onChange={(e) => setNoteContent(e.target.value)}
                    className="w-full rounded-md border border-input bg-background p-2 text-sm"
                  />
                </div>
                <Button type="submit" variant="accent" size="sm" className="w-full">
                  Save Private Note
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card className="lg:col-span-2">
            <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
              <CardTitle className="text-base">My Private Notes ({notes.length})</CardTitle>
              <div className="flex gap-2">
                <Input
                  value={noteSearch}
                  onChange={(e) => setNoteSearch(e.target.value)}
                  placeholder="Search notes..."
                  className="h-8 w-44 text-xs"
                />
                <Button size="sm" variant="outline" onClick={handleExportNotes}>
                  <Download className="h-3.5 w-3.5" />
                  Export
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {notes.length === 0 ? (
                <p className="text-muted-foreground">No personal notes created yet.</p>
              ) : (
                notes.map((n) => (
                  <div key={n.id} className="rounded border p-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="text-sm font-semibold">{n.title}</div>
                        <div className="mt-1 flex flex-wrap gap-1">
                          <Badge variant="outline">{n.collection_name}</Badge>
                          {(n.tags ?? []).map((t) => (
                            <Badge key={t} variant="muted">
                              #{t}
                            </Badge>
                          ))}
                        </div>
                      </div>
                      <div className="flex gap-1">
                        <Button
                          size="sm"
                          variant={n.is_pinned ? "accent" : "outline"}
                          onClick={() =>
                            void apiClient
                              .updatePersonalNote(n.id, { is_pinned: !n.is_pinned })
                              .then(() => loadAll())
                          }
                        >
                          <Pin className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            void apiClient.deletePersonalNote(n.id).then(() => loadAll())
                          }
                        >
                          <Trash2 className="h-3.5 w-3.5 text-destructive" />
                        </Button>
                      </div>
                    </div>
                    <p className="mt-2 whitespace-pre-wrap text-sm">{n.content}</p>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "flashcards" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Published Flashcard Decks</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {decks.length === 0 ? (
                <p className="text-muted-foreground">No published flashcard decks available.</p>
              ) : (
                decks.map((d) => (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => {
                      setActiveDeck(d);
                      setCardIndex(0);
                      setFlipped(false);
                    }}
                    className={`w-full rounded border p-2.5 text-left ${
                      activeDeck?.id === d.id
                        ? "border-accent bg-accent/10"
                        : "hover:bg-secondary/60"
                    }`}
                  >
                    <div className="font-semibold">{d.title}</div>
                    <div className="text-muted-foreground">
                      {d.category} · {d.cards.length} cards
                    </div>
                  </button>
                ))
              )}
            </CardContent>
          </Card>

          <Card className="lg:col-span-2">
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle className="text-base">{activeDeck?.title ?? "Flashcard Viewer"}</CardTitle>
                <CardDescription>
                  {cards.length > 0 ? `Card ${cardIndex + 1} of ${cards.length}` : "Select a deck"}
                </CardDescription>
              </div>
              {cards.length > 1 && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setCardIndex(Math.floor(Math.random() * cards.length));
                    setFlipped(false);
                  }}
                >
                  <Shuffle className="h-3.5 w-3.5" />
                  Shuffle
                </Button>
              )}
            </CardHeader>
            <CardContent className="space-y-4">
              {currentCard ? (
                <>
                  <button
                    type="button"
                    onClick={() => setFlipped((f) => !f)}
                    className="flex min-h-[220px] w-full flex-col items-center justify-center rounded-lg border-2 border-dashed p-6 text-center transition-colors hover:border-accent"
                  >
                    <Badge variant="outline" className="mb-3">
                      {flipped ? "Answer" : "Front Question (Click to flip)"}
                    </Badge>
                    <div className="text-lg font-medium">
                      {flipped ? currentCard.answer_en : currentCard.question_en}
                    </div>
                    {(flipped ? currentCard.answer_ta : currentCard.question_ta) && (
                      <div className="mt-2 text-sm text-muted-foreground">
                        {flipped ? currentCard.answer_ta : currentCard.question_ta}
                      </div>
                    )}
                    {flipped && currentCard.explanation && (
                      <p className="mt-3 text-xs text-muted-foreground">{currentCard.explanation}</p>
                    )}
                  </button>

                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={cardIndex === 0}
                        onClick={() => {
                          setCardIndex((i) => Math.max(0, i - 1));
                          setFlipped(false);
                        }}
                      >
                        Previous
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={cardIndex >= cards.length - 1}
                        onClick={() => {
                          setCardIndex((i) => Math.min(cards.length - 1, i + 1));
                          setFlipped(false);
                        }}
                      >
                        Next
                      </Button>
                    </div>

                    <div className="flex gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          void apiClient
                            .submitFlashcardReview(currentCard.id, "NEEDS_REVISION")
                            .then(() => toast({ variant: "info", title: "Marked for revision" }))
                        }
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                        Needs Revision
                      </Button>
                      <Button
                        size="sm"
                        variant="accent"
                        onClick={() =>
                          void apiClient
                            .submitFlashcardReview(currentCard.id, "KNOWN")
                            .then(() => {
                              toast({ variant: "success", title: "Marked as known" });
                              if (cardIndex < cards.length - 1) {
                                setCardIndex((i) => i + 1);
                                setFlipped(false);
                              }
                            })
                        }
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Known
                      </Button>
                    </div>
                  </div>
                </>
              ) : (
                <p className="text-sm text-muted-foreground">No flashcards in selected deck.</p>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "revision" && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base">Quick Revision Sheets</CardTitle>
              <CardDescription>
                One-page summaries, key dates, definitions, timelines, and formula sheets.
              </CardDescription>
            </div>
            <Button size="sm" variant="outline" onClick={() => window.print()}>
              <Printer className="h-3.5 w-3.5" />
              Print View
            </Button>
          </CardHeader>
          <CardContent className="grid gap-3 md:grid-cols-2">
            {revisions.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                No published quick revision materials available yet.
              </p>
            ) : (
              revisions.map((rev) => (
                <div key={rev.id} className="flex items-center justify-between rounded border p-3 text-xs">
                  <div>
                    <div className="font-semibold">{rev.title_en}</div>
                    <Badge variant="outline" className="mt-1">
                      {rev.content_type}
                    </Badge>
                  </div>
                  <Button
                    size="sm"
                    variant="accent"
                    onClick={() => navigate(`/dashboard/study-materials/${rev.id}`)}
                  >
                    Open Sheet
                  </Button>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

