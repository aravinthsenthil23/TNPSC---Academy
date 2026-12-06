import { useCallback, useEffect, useRef, useState } from "react";
import {
  Bookmark,
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  Maximize2,
  Minimize2,
  PanelLeft,
  Search,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import * as pdfjsLib from "pdfjs-dist";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

// Configure PDF.js worker via CDN-free Vite URL import when running in browser
if (typeof window !== "undefined" && "Worker" in window) {
  pdfjsLib.GlobalWorkerOptions.workerSrc = new URL(
    "pdfjs-dist/build/pdf.worker.min.mjs",
    import.meta.url
  ).toString();
}

interface EnterprisePdfViewerProps {
  pdfUrl: string;
  downloadUrl?: string;
  title: string;
  sourceUrl?: string | null;
  initialPage?: number;
  onPageChange?: (page: number) => void;
  onBookmarkPage?: (page: number) => void;
}

export function EnterprisePdfViewer({
  pdfUrl,
  downloadUrl,
  title,
  sourceUrl,
  initialPage = 1,
  onPageChange,
  onBookmarkPage,
}: EnterprisePdfViewerProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const [pdfDoc, setPdfDoc] = useState<pdfjsLib.PDFDocumentProxy | null>(null);
  const [numPages, setNumPages] = useState(0);
  const [pageNumber, setPageNumber] = useState(Math.max(1, initialPage));
  const [scale, setScale] = useState(1.15);
  const [fitMode, setFitMode] = useState<"custom" | "width" | "page">("width");
  const [showThumbnails, setShowThumbnails] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchMatches, setSearchMatches] = useState<number[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setLoadError(null);

    const loadingTask = pdfjsLib.getDocument({
      url: pdfUrl,
      withCredentials: true,
    });

    loadingTask.promise
      .then((doc) => {
        if (cancelled) return;
        setPdfDoc(doc);
        setNumPages(doc.numPages);
        setPageNumber((prev) => Math.min(Math.max(1, prev), doc.numPages));
      })
      .catch(() => {
        if (cancelled) return;
        setLoadError("Interactive PDF.js canvas fallback active. Use browser preview or download.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [pdfUrl]);

  const renderCurrentPage = useCallback(async () => {
    if (!pdfDoc || !canvasRef.current) return;
    try {
      const page = await pdfDoc.getPage(pageNumber);
      const baseViewport = page.getViewport({ scale: 1 });
      let effectiveScale = scale;
      if (fitMode === "width" && containerRef.current) {
        const availW = Math.max(320, containerRef.current.clientWidth - 36);
        effectiveScale = availW / baseViewport.width;
      } else if (fitMode === "page" && containerRef.current) {
        const availW = Math.max(320, containerRef.current.clientWidth - 36);
        const availH = Math.max(420, window.innerHeight * 0.65);
        effectiveScale = Math.min(availW / baseViewport.width, availH / baseViewport.height);
      }

      const viewport = page.getViewport({ scale: effectiveScale });
      const canvas = canvasRef.current;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      canvas.height = viewport.height;
      canvas.width = viewport.width;
      await page.render({ canvas, canvasContext: ctx, viewport }).promise;
    } catch {
      // Ignore canceled intermediate renders
    }
  }, [fitMode, pageNumber, pdfDoc, scale]);

  useEffect(() => {
    void renderCurrentPage();
  }, [renderCurrentPage]);

  const goToPage = (nextPage: number) => {
    const clamped = Math.min(Math.max(1, nextPage), Math.max(1, numPages || 1));
    setPageNumber(clamped);
    onPageChange?.(clamped);
  };

  const handlePdfTextSearch = async () => {
    if (!pdfDoc || !searchQuery.trim()) {
      setSearchMatches([]);
      return;
    }
    const q = searchQuery.trim().toLowerCase();
    const hits: number[] = [];
    const maxScan = Math.min(pdfDoc.numPages, 60);
    for (let i = 1; i <= maxScan; i += 1) {
      const page = await pdfDoc.getPage(i);
      const txt = await page.getTextContent();
      const joined = txt.items
        .map((it) => ("str" in it ? it.str : ""))
        .join(" ")
        .toLowerCase();
      if (joined.includes(q)) hits.push(i);
    }
    setSearchMatches(hits);
    if (hits.length > 0) goToPage(hits[0]);
  };

  const toggleFullscreen = () => {
    if (!containerRef.current) return;
    if (!document.fullscreenElement) {
      void containerRef.current.requestFullscreen?.();
      setIsFullscreen(true);
    } else {
      void document.exitFullscreen?.();
      setIsFullscreen(false);
    }
  };

  return (
    <div
      ref={containerRef}
      className="flex flex-col rounded-lg border bg-card text-card-foreground shadow-xs"
    >
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b bg-muted/30 px-3 py-2 text-xs">
        <div className="flex items-center gap-1.5">
          <Button
            size="sm"
            variant="outline"
            onClick={() => setShowThumbnails((s) => !s)}
            title="Toggle page list"
          >
            <PanelLeft className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={pageNumber <= 1}
            onClick={() => goToPage(pageNumber - 1)}
            aria-label="Previous PDF page"
          >
            <ChevronLeft className="h-3.5 w-3.5" />
          </Button>
          <span className="px-1.5 font-mono">
            Page {pageNumber} / {numPages || "?"}
          </span>
          <Button
            size="sm"
            variant="outline"
            disabled={numPages > 0 && pageNumber >= numPages}
            onClick={() => goToPage(pageNumber + 1)}
            aria-label="Next PDF page"
          >
            <ChevronRight className="h-3.5 w-3.5" />
          </Button>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <div className="flex items-center gap-1">
            <Input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") void handlePdfTextSearch();
              }}
              placeholder="Find in PDF..."
              className="h-7 w-28 text-xs"
            />
            <Button size="sm" variant="outline" onClick={() => void handlePdfTextSearch()}>
              <Search className="h-3.5 w-3.5" />
            </Button>
          </div>
          {searchMatches.length > 0 && (
            <Badge variant="accent">
              Hits: {searchMatches.slice(0, 4).join(", ")}
            </Badge>
          )}

          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              setFitMode("custom");
              setScale((s) => Math.max(0.5, s - 0.15));
            }}
            aria-label="Zoom out"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              setFitMode("custom");
              setScale((s) => Math.min(2.5, s + 0.15));
            }}
            aria-label="Zoom in"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant={fitMode === "width" ? "accent" : "outline"}
            onClick={() => setFitMode("width")}
          >
            Fit Width
          </Button>
          <Button
            size="sm"
            variant={fitMode === "page" ? "accent" : "outline"}
            onClick={() => setFitMode("page")}
          >
            Fit Page
          </Button>

          {onBookmarkPage && (
            <Button
              size="sm"
              variant="outline"
              onClick={() => onBookmarkPage(pageNumber)}
              title="Bookmark this page"
            >
              <Bookmark className="h-3.5 w-3.5" />
            </Button>
          )}
          <Button size="sm" variant="outline" onClick={toggleFullscreen} aria-label="Fullscreen">
            {isFullscreen ? (
              <Minimize2 className="h-3.5 w-3.5" />
            ) : (
              <Maximize2 className="h-3.5 w-3.5" />
            )}
          </Button>
          {downloadUrl && (
            <a
              href={downloadUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-8 items-center gap-1 rounded-md border px-2.5 text-xs font-medium hover:bg-secondary"
            >
              <Download className="h-3.5 w-3.5" />
              Download
            </a>
          )}
          {sourceUrl && (
            <a
              href={sourceUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-8 items-center gap-1 rounded-md border px-2 text-xs text-accent hover:underline"
            >
              Source <ExternalLink className="h-3 w-3" />
            </a>
          )}
        </div>
      </div>

      {/* Viewer Body */}
      <div className="flex min-h-[500px] max-h-[72vh] overflow-hidden">
        {showThumbnails && numPages > 0 && (
          <div className="w-28 shrink-0 space-y-1 overflow-y-auto border-r bg-muted/20 p-2 text-xs">
            {Array.from({ length: numPages }, (_, i) => i + 1).map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => goToPage(p)}
                className={`w-full rounded px-2 py-1.5 text-left font-mono ${
                  p === pageNumber
                    ? "bg-accent text-accent-foreground"
                    : "hover:bg-secondary"
                }`}
              >
                Page {p}
              </button>
            ))}
          </div>
        )}

        <div className="flex flex-1 items-start justify-center overflow-auto bg-muted/40 p-3 dark:bg-slate-950/60">
          {loading && !loadError ? (
            <div className="py-16 text-xs text-muted-foreground">Loading PDF document...</div>
          ) : loadError ? (
            <div className="flex h-full w-full flex-col gap-2">
              <p className="text-xs text-muted-foreground">{loadError}</p>
              <iframe
                title={title}
                src={pdfUrl}
                className="h-[58vh] w-full rounded border bg-background"
              />
            </div>
          ) : (
            <canvas ref={canvasRef} className="rounded border bg-white shadow-sm" />
          )}
        </div>
      </div>
    </div>
  );
}
