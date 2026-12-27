import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { FilePlus2, FileText, PanelLeft, Pencil, Search, House, ImagePlus, Moon, Settings, Sun, Trash2, X, Minus, Maximize2 } from "lucide-react";
import { Dock, type DockItemConfig } from "@/components/ui/dock";
import { api, type Paper, type Results, type Test } from "@/features/paper-tests/api";
import { PaperReview } from "@/features/paper-tests/PaperReview";
import { PaperDropZone } from "@/features/paper-tests/PaperDropZone";
import { ExtractionActivity } from "@/features/paper-tests/ExtractionActivity";
import { ReviewResults } from "@/features/paper-tests/ReviewResults";
import { Runner } from "@/features/paper-tests/Runner";
import wallpaper from "@/assets/her-victory-wallpaper.svg";
import logo from "@/assets/her-victory-logo.png";
import { useTheme } from "@/contexts/ThemeContext";
import { useOptionalToast } from "@/contexts/ToastContext";

type Location = { kind: "paper" | "test" | "results"; id: string } | null;
type HistoryAction = {
  mode: "rename" | "delete";
  item: { kind: NonNullable<Location>["kind"] | "wallpaper"; id: string; title: string };
  anchor: DOMRect;
};
const historyGroups = ["Today", "Yesterday", "Previous 7 days", "Previous 30 days", "Older", "Uploaded Papers"];
function historyGroup(timestamp?: string) {
  const date = new Date(timestamp ?? "");
  if (Number.isNaN(date.getTime())) return "Older";
  const day = (value: Date) => Date.UTC(value.getFullYear(), value.getMonth(), value.getDate());
  const age = (day(new Date()) - day(date)) / 86400000;
  return historyGroups[age <= 0 ? 0 : age === 1 ? 1 : age <= 7 ? 2 : age <= 30 ? 3 : 4];
}
const wallpapers = [
  { id: "original", name: "Original", background: `url("${wallpaper}")` },
  { id: "ocean", name: "Ocean", background: "radial-gradient(ellipse at 72% 10%, #7dd3fc, transparent 55%), linear-gradient(145deg, #075985, #172554)" },
  { id: "dusk", name: "Dusk", background: "radial-gradient(ellipse at 18% 90%, #fb7185, transparent 58%), linear-gradient(145deg, #312e81, #6b21a8)" },
  { id: "forest", name: "Forest", background: "radial-gradient(ellipse at 62% 15%, #6ee7b7, transparent 54%), linear-gradient(155deg, #047857, #022c22)" },
];
const wallpaperPreference = "tnpsc-desktop-wallpaper";
const customWallpaperPreference = "tnpsc-desktop-wallpaper-photo";

type WallpaperCrop = {
  image: HTMLImageElement;
  aspect: number;
  zoom: number;
  horizontal: number;
  vertical: number;
};

function drawWallpaperCrop(canvas: HTMLCanvasElement, crop: WallpaperCrop, maxSize: number) {
  const { image, aspect, zoom, horizontal, vertical } = crop;
  const width = Math.min(image.naturalWidth, image.naturalHeight * aspect) / zoom;
  const height = width / aspect;
  const x = (image.naturalWidth - width) * horizontal / 100;
  const y = (image.naturalHeight - height) * vertical / 100;
  const scale = Math.min(1, maxSize / Math.max(width, height));
  canvas.width = Math.max(1, Math.round(width * scale));
  canvas.height = Math.max(1, Math.round(height * scale));
  const context = canvas.getContext("2d");
  if (!context) return false;
  context.drawImage(image, x, y, width, height, 0, 0, canvas.width, canvas.height);
  return true;
}

function initialLocation(): Location {
  const query = new URLSearchParams(window.location.search);
  for (const kind of ["paper", "test", "results"] as const) {
    const id = query.get(kind);
    if (id) return { kind, id };
  }
  return null;
}

export default function App() {
  const { theme, toggleTheme } = useTheme();
  const notifications = useOptionalToast();
  const [location, setLocation] = useState<Location>(initialLocation);
  const [windowState, setWindowState] = useState<"open" | "minimized" | "closed">(() => initialLocation() ? "open" : "closed");
  const applicationOpen = windowState === "open";
  const [expanded, setExpanded] = useState(false);
  const [now, setNow] = useState(() => new Date());
  const settingsDialog = useRef<HTMLDialogElement>(null);
  const [wallpaperId, setWallpaperId] = useState(() => {
    try {
      return window.localStorage.getItem(wallpaperPreference);
    } catch {
      return null;
    }
  });
  const [customWallpaper, setCustomWallpaper] = useState(() => {
    try {
      return window.localStorage.getItem(customWallpaperPreference);
    } catch {
      return null;
    }
  });
  const [wallpaperError, setWallpaperError] = useState("");
  const [loadingWallpaper, setLoadingWallpaper] = useState(false);
  const [wallpaperCrop, setWallpaperCrop] = useState<WallpaperCrop>();
  const cropPreview = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    if (cropPreview.current && wallpaperCrop) {
      drawWallpaperCrop(cropPreview.current, wallpaperCrop, 768);
    }
  }, [wallpaperCrop]);
  const wallpaperOptions = customWallpaper
    ? [...wallpapers, { id: "custom", name: "My Photo", background: `url("${customWallpaper}")` }]
    : wallpapers;
  const selectedWallpaper = wallpaperOptions.find(({ id }) => id === wallpaperId) ?? wallpapers[0];
  const [paper, setPaper] = useState<Paper>();
  const [test, setTest] = useState<Test>();
  const [results, setResults] = useState<Results>();
  const [file, setFile] = useState<File>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [recent, setRecent] = useState<{ documents: Paper[]; mock_tests: Test[] }>();
  const [desktop, setDesktop] = useState(() => window.innerWidth >= 1024);
  const [rail, setRail] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const sidebarOpen = desktop ? !rail : drawer;
  const sidebarToggle = useRef<HTMLButtonElement>(null);
  const drawerClose = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!desktop && drawer) drawerClose.current?.focus();
  }, [desktop, drawer]);
  const searchDialog = useRef<HTMLDialogElement>(null);
  const [query, setQuery] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const [historyRefresh, setHistoryRefresh] = useState(0);
  const historyDialog = useRef<HTMLDialogElement>(null);
  const [historyAction, setHistoryAction] = useState<HistoryAction>();
  const [historyName, setHistoryName] = useState("");
  const [historyError, setHistoryError] = useState("");
  const [historyBusy, setHistoryBusy] = useState(false);
  useEffect(() => {
    const dialog = historyDialog.current;
    if (!historyAction || !dialog) return;
    dialog.showModal();
    const { anchor } = historyAction;
    const { offsetWidth, offsetHeight } = dialog;
    const left = anchor.right + offsetWidth + 20 < window.innerWidth
      ? anchor.right + 8 : anchor.right - offsetWidth;
    dialog.style.left = Math.max(12, Math.min(left, window.innerWidth - offsetWidth - 12)) + "px";
    dialog.style.top = Math.max(12, Math.min(anchor.top, window.innerHeight - offsetHeight - 12)) + "px";
  }, [historyAction]);
  const [recentError, setRecentError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const activeDockItemId = applicationOpen ? "app" : "home";

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const [clockText, dayPeriod] = new Intl.DateTimeFormat("en-US", { hour: "numeric", minute: "2-digit", hour12: true }).format(now).split(/\s+/);
  const dateText = new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "2-digit", year: "numeric" }).format(now);
  const dateValue = dateText.split("/").reverse().join("-");

  function selectWallpaper(id: string) {
    setWallpaperId(id);
    try {
      window.localStorage.setItem(wallpaperPreference, id);
    } catch {
      // The selected wallpaper still applies for this session.
    }
  }

  async function chooseWallpaper(photo: File) {
    setWallpaperError("");
    setLoadingWallpaper(true);
    const photoUrl = URL.createObjectURL(photo);
    try {
      const image = new Image();
      image.src = photoUrl;
      await image.decode();
      if (settingsDialog.current?.open) {
        setWallpaperCrop({ image, aspect: window.innerWidth / window.innerHeight, zoom: 1, horizontal: 50, vertical: 50 });
      }
    } catch {
      setWallpaperError("This photo couldn’t be opened. Choose a JPEG, PNG, or WebP image.");
    } finally {
      URL.revokeObjectURL(photoUrl);
      setLoadingWallpaper(false);
    }
  }

  function applyWallpaperCrop() {
    if (!wallpaperCrop) return;
    const canvas = document.createElement("canvas");
    let wallpaperData: string;
    try {
      if (!drawWallpaperCrop(canvas, wallpaperCrop, 2560)) throw new Error("Canvas unavailable");
      wallpaperData = canvas.toDataURL("image/webp", 0.85);
      if (wallpaperData === "data:,") throw new Error("Image encoding failed");
    } catch {
      setWallpaperError("This crop couldn’t be applied. Try another photo.");
      return;
    }

    setCustomWallpaper(wallpaperData);
    setWallpaperId("custom");
    setWallpaperCrop(undefined);
    setWallpaperError("");
    try {
      window.localStorage.setItem(customWallpaperPreference, wallpaperData);
      window.localStorage.setItem(wallpaperPreference, "custom");
    } catch {
      setWallpaperError("Your photo is applied for this session. Browser storage could not save it.");
    }
  }

  function open(next: Location) {
    setError(""); setPaper(undefined); setTest(undefined); setResults(undefined); setDrawer(false);
    setLocation(next);
    window.history.replaceState({}, "", next ? `/?${next.kind}=${encodeURIComponent(next.id)}` : "/");
  }

  function goHome() {
    setExpanded(false);
    open(null);
    setWindowState("closed");
  }

  useEffect(() => {
    function dismissExpanded(event: KeyboardEvent) {
      if (event.key === "Escape" && applicationOpen && expanded && !drawer && !document.querySelector("dialog[open]")) {
        setExpanded(false);
      }
    }
    window.addEventListener("keydown", dismissExpanded);
    return () => window.removeEventListener("keydown", dismissExpanded);
  }, [applicationOpen, expanded, drawer]);

  useEffect(() => {
    if (!location) return;
    let alive = true;
    let timer: number;
    async function poll() {
      if (!location) return;
      try {
        const { kind, id } = location;
        if (kind === "paper") {
          const data = await api<Paper>(`/documents/${id}`);
          if (!alive) return;
          setPaper(data);
          if (["PENDING", "EXTRACTING"].includes(data.extraction_status)) timer = window.setTimeout(poll, 1200);
        } else if (kind === "test") {
          const data = await api<Test>(`/mock-tests/${id}`);
          if (!alive) return;
          if (data.status !== "IN_PROGRESS") open({ kind: "results", id });
          else setTest(data);
        } else {
          const data = await api<Results>(`/mock-tests/${id}/results`);
          if (!alive) return;
          setResults(data);
          if (["SUBMITTED", "EVALUATING"].includes(data.status)) {
            const retryAt = data.verification_retry_at ? Date.parse(data.verification_retry_at) : 0;
            const delay = retryAt > Date.now() ? Math.min(10000, Math.max(1200, retryAt - Date.now())) : 1200;
            timer = window.setTimeout(poll, delay);
          }
        }
        if (alive) setError("");
      } catch (cause) {
        if (alive) setError(cause instanceof Error ? cause.message : "Could not read workspace status.");
      }
    }
    void poll();
    return () => { alive = false; clearTimeout(timer); };
  }, [location, refresh]);

  async function action(callback: () => Promise<void>) {
    setBusy(true); setError("");
    try {
      await callback();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The request failed.");
    } finally {
      setBusy(false);
    }
  }

  function upload() {
    if (!file) return;
    if (file.size === 0) {
      setError("This file is empty (0 bytes). Download or export a new copy, then upload it again.");
      return;
    }
    void action(async () => {
      const body = new FormData();
      body.append("file", file);
      const uploaded = await api<{ document_id: string }>("/documents/upload", "POST", body);
      setFile(undefined);
      open({ kind: "paper", id: uploaded.document_id });
    });
  }

  useEffect(() => {
    const resize = () => {
      setDesktop(window.innerWidth >= 1024);
      if (window.innerWidth >= 1024) setDrawer(false);
    };
    const shortcut = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k" && !document.querySelector("dialog[open]")) {
        event.preventDefault();
        showSearch();
      }
    };
    window.addEventListener("resize", resize);
    window.addEventListener("keydown", shortcut);
    return () => {
      window.removeEventListener("resize", resize);
      window.removeEventListener("keydown", shortcut);
    };
  }, []);

  useEffect(() => {
    if (!applicationOpen && !searchOpen) return;
    let active = true;
    setRecentError("");
    const timer = window.setTimeout(() => {
      void api<NonNullable<typeof recent>>("/mock-tests").then((data) => {
        if (active) setRecent(data);
      }).catch(() => {
        if (active) setRecentError("History is unavailable. Try refreshing.");
      });
    }, 0);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [applicationOpen, searchOpen, location, historyRefresh, paper?.extraction_status, results?.status]);

  function showSearch() {
    setQuery("");
    setSearchOpen(true);
    searchDialog.current?.showModal();
  }

  function newUpload() {
    open(null);
    setFile(undefined);
    setWindowState("open");
  }

  function toggleSidebar() {
    if (desktop) setRail((value) => !value);
    else setDrawer((value) => !value);
  }

  function dismissSidebar() {
    setDrawer(false);
    window.requestAnimationFrame(() => sidebarToggle.current?.focus());
  }

  const history = [
    ...(recent?.mock_tests ?? []).map((item) => ({
      id: item.mock_test_id,
      title: item.title,
      kind: item.status === "IN_PROGRESS" ? "test" as const : "results" as const,
      group: historyGroup(item.started_at ?? item.submitted_at ?? undefined),
      time: Date.parse(item.started_at ?? item.submitted_at ?? "") || 0,
      color: item.status === "EVALUATED" ? "bg-emerald-500" : item.status === "IN_PROGRESS" ? "bg-sky-500" : "bg-amber-500",
      status: item.status.replaceAll("_", " ").toLowerCase(),
    })),
    ...(recent?.documents ?? []).map((item) => ({
      id: item.document_id,
      title: item.filename,
      kind: "paper" as const,
      group: "Uploaded Papers",
      time: 0,
      color: ["PENDING", "EXTRACTING"].includes(item.extraction_status) ? "bg-amber-500" : "bg-slate-400",
      status: item.extraction_status.toLowerCase(),
    })),
  ].sort((first, second) => second.time - first.time);
  const matches = history.filter((item) => item.title.toLowerCase().includes(query.trim().toLowerCase()));
  const backgroundTask = paper && ["PENDING", "EXTRACTING"].includes(paper.extraction_status)
    ? "Extracting" : results && ["SUBMITTED", "EVALUATING"].includes(results.status) ? "Evaluating" : null;

  function beginHistoryAction(mode: HistoryAction["mode"], item: HistoryAction["item"], trigger: HTMLButtonElement) {
    setHistoryName(item.title);
    setHistoryError("");
    setHistoryAction({ mode, item, anchor: trigger.getBoundingClientRect() });
  }

  async function confirmHistoryAction() {
    if (!historyAction || historyBusy) return;
    const { mode, item } = historyAction;
    const name = historyName.trim();
    if (mode === "rename" && !name) return;
    const isPaper = item.kind === "paper";
    const endpoint = (isPaper ? "/documents/" : "/mock-tests/") + encodeURIComponent(item.id);
    setHistoryBusy(true);
    setHistoryError("");
    try {
      if (item.kind === "wallpaper") {
        window.localStorage.removeItem(customWallpaperPreference);
        setCustomWallpaper(null);
        setWallpaperError("");
        if (selectedWallpaper.id === "custom") selectWallpaper("original");
      } else if (mode === "rename") {
        await api(endpoint, "PATCH", { name });
        setRecent((current) => current && ({
          documents: current.documents.map((record) => isPaper && record.document_id === item.id ? { ...record, filename: name } : record),
          mock_tests: current.mock_tests.map((record) => !isPaper && record.mock_test_id === item.id ? { ...record, title: name } : record),
        }));
        setPaper((current) => isPaper && current?.document_id === item.id ? { ...current, filename: name } : current);
        setTest((current) => !isPaper && current?.mock_test_id === item.id ? { ...current, title: name } : current);
        setResults((current) => !isPaper && current?.mock_test_id === item.id ? { ...current, title: name } : current);
      } else {
        await api(endpoint, "DELETE");
        const activeDocument = test?.document_id ?? results?.document_id
          ?? recent?.mock_tests.find((record) => record.mock_test_id === location?.id)?.document_id;
        if (location?.id === item.id || (isPaper && activeDocument === item.id)) open(null);
        setRecent((current) => current && ({
          documents: current.documents.filter((record) => !isPaper || record.document_id !== item.id),
          mock_tests: current.mock_tests.filter((record) => isPaper ? record.document_id !== item.id : record.mock_test_id !== item.id),
        }));
      }
      if (item.kind !== "wallpaper") setHistoryRefresh((value) => value + 1);
      historyDialog.current?.close();
      const title = item.kind === "wallpaper" ? "Wallpaper deleted" : mode === "rename" ? "Name updated" : "Removed from history";
      notifications?.toast({ title, variant: "success" });
    } catch (cause) {
      setHistoryError(cause instanceof Error ? cause.message : "Could not update history.");
    } finally {
      setHistoryBusy(false);
    }
  }

  function historyRow(item: (typeof history)[number], fromSearch = false) {
    return (
      <div key={item.id} className="group flex h-8 items-center rounded-lg hover:bg-black/5 dark:hover:bg-white/10">
      <button type="button" title={item.title + " · " + item.status}
        aria-current={location?.id === item.id ? "page" : undefined}
        className="flex h-8 min-w-0 flex-1 items-center gap-2 rounded-lg px-2.5 text-left text-[13px] aria-[current=page]:bg-black/[0.08] aria-[current=page]:font-medium dark:aria-[current=page]:bg-white/[0.14]"
        onClick={() => {
          if (fromSearch) searchDialog.current?.close();
          setWindowState("open");
          open({ kind: item.kind, id: item.id });
        }}>
        <span className={"size-2 shrink-0 rounded-full " + item.color} aria-hidden="true" />
        <span className="truncate">{item.title}</span><span className="sr-only">{item.status}</span>
      </button>
      {!fromSearch && <div className="flex shrink-0 items-center pr-1">
        <Button variant="ghost" size="icon" className="size-6 text-muted-foreground" aria-label={"Rename " + item.title} title="Rename" aria-haspopup="dialog" onClick={(event) => beginHistoryAction("rename", item, event.currentTarget)}><Pencil className="size-3.5" /></Button>
        <Button variant="ghost" size="icon" className="size-6 text-muted-foreground hover:text-destructive" aria-label={"Delete " + item.title} title="Delete" aria-haspopup="dialog" onClick={(event) => beginHistoryAction("delete", item, event.currentTarget)}><Trash2 className="size-3.5" /></Button>
      </div>}
      </div>
    );
  }

  const dockItems: DockItemConfig[] = [
    {
      id: "home",
      label: "Home",
      icon: <House className="h-5 w-5" aria-hidden="true" />,
      tileGradientClass: "from-rose-400 to-pink-600",
      onSelect: goHome,
    },
    {
      id: "app",
      separatorBefore: true,
      label: "Open Her Victory",
      icon: <img src={logo} alt="" className="h-5 w-8 rounded-sm bg-black object-contain" />,
      tileGradientClass: "from-sky-400 to-blue-600",
      onSelect: () => {
        setWindowState("open");
        if (windowState === "closed") setError("");
      },
    },
  ];

  return (
    <div
      className="her-victory-shell relative isolate min-h-screen bg-cover bg-center bg-fixed text-foreground [font-family:-apple-system,BlinkMacSystemFont,'SF_Pro_Text',Inter,'Noto_Sans_Tamil',system-ui,sans-serif]"
      style={{
        backgroundColor: "#0b79b7",
        backgroundImage: selectedWallpaper.background,
      }}
    >
      <div aria-hidden="true" className={`pointer-events-none absolute inset-0 z-0 ${theme === "dark" ? "bg-slate-950/60" : "bg-slate-950/15"}`} />
      <div className={"relative z-10 min-h-screen print:pb-0 " + (applicationOpen ? "pb-12" : "pb-28")}>
      <header className="sticky top-0 z-40 flex h-7 items-center justify-end border-b border-white/20 bg-white/80 px-2 text-xs text-slate-900 backdrop-blur-2xl dark:bg-neutral-900/80 dark:text-white print:hidden sm:px-4">
        <div className="flex shrink-0 items-center gap-1 sm:gap-2">
          {backgroundTask && <span className="hidden rounded-full bg-primary/10 px-2 py-0.5 font-medium text-primary sm:inline">{backgroundTask}</span>}
          {applicationOpen && <Button variant="ghost" size="sm" aria-label="Search workspace" aria-haspopup="dialog" className="h-6 gap-1 rounded-md px-1.5" onClick={showSearch}>
            <Search className="size-3.5" /><kbd className="hidden sm:inline">{/Mac|iPhone|iPad/.test(navigator.platform) ? "⌘ K" : "Ctrl K"}</kbd>
          </Button>}
          <Button variant="ghost" size="icon" aria-label="Settings" title="Settings" aria-haspopup="dialog" className="size-6 rounded-md" onClick={() => settingsDialog.current?.showModal()}><Settings className="size-3.5" /></Button>
          <Button variant="ghost" size="icon" className="size-6 rounded-md" aria-label={"Switch to " + (theme === "light" ? "dark" : "light") + " mode"} onClick={toggleTheme}>
            {theme === "light" ? <Moon className="size-3.5" /> : <Sun className="size-3.5" />}
          </Button>
          <time aria-label={"Current local date " + dateText} dateTime={dateValue} className="font-medium tabular-nums">{dateText}</time>
          <time dateTime={now.toISOString()} className="hidden font-medium tabular-nums xl:inline">{clockText} {dayPeriod}</time>
        </div>
      </header>
      <dialog ref={historyDialog} aria-labelledby="history-action-title" aria-describedby="history-action-description"
        className="fixed m-0 w-[min(20rem,calc(100%-1.5rem))] rounded-2xl border border-black/10 bg-white/95 p-0 text-foreground shadow-2xl backdrop-blur-2xl backdrop:bg-black/20 dark:border-white/15 dark:bg-[#252528]/95"
        onClose={() => setHistoryAction(undefined)}
        onCancel={(event) => { if (historyBusy) event.preventDefault(); }}>
        {historyAction && <form className="space-y-3 p-4" onSubmit={(event) => { event.preventDefault(); void confirmHistoryAction(); }}>
          <div className="flex items-start gap-3">
            <span className={"grid size-9 shrink-0 place-items-center rounded-xl " + (historyAction.mode === "delete" ? "bg-destructive/10 text-destructive" : "bg-primary/10 text-primary")}>
              {historyAction.mode === "delete" ? <Trash2 className="size-4" /> : <Pencil className="size-4" />}
            </span>
            <div className="min-w-0">
              <h2 id="history-action-title" className="text-sm font-semibold">
                {historyAction.mode === "delete" ? "Delete" : "Rename"} {historyAction.item.kind === "wallpaper" ? "wallpaper" : historyAction.item.kind === "paper" ? "paper" : "mock test"}?
              </h2>
              <p id="history-action-description" className="mt-1 break-words text-xs text-muted-foreground">
                {historyAction.mode === "rename" ? "Enter a new name for this history item." : <>
                  <span className="font-medium text-foreground">{historyAction.item.title}</span> will be permanently deleted.
                  {historyAction.item.kind === "paper" && " Its mock tests and results will also be deleted."}
                  {historyAction.item.kind === "wallpaper" && selectedWallpaper.id === "custom" && " The Original wallpaper will be restored."}
                </>}
              </p>
            </div>
          </div>
          {historyAction.mode === "rename" && <input autoFocus aria-label="New name" required maxLength={255} disabled={historyBusy}
            value={historyName} onChange={(event) => setHistoryName(event.target.value)}
            className="h-8 w-full rounded-md border bg-background px-2 text-sm" />}
          {historyError && <p role="alert" className="text-xs text-destructive">{historyError}</p>}
          <div className="flex justify-end gap-2">
            <Button size="sm" variant="outline" disabled={historyBusy} onClick={() => historyDialog.current?.close()}>Cancel</Button>
            <Button type="submit" size="sm" variant={historyAction.mode === "delete" ? "destructive" : "default"}
              className={historyAction.mode === "delete" ? "bg-red-700 hover:bg-red-800 dark:bg-red-600 dark:hover:bg-red-700" : undefined}
              disabled={historyBusy || (historyAction.mode === "rename" && !historyName.trim())}>
              {historyAction.mode === "delete" ? "Delete" : "Save"}
            </Button>
          </div>
        </form>}
      </dialog>
      <dialog ref={searchDialog} onClose={() => setSearchOpen(false)} aria-label="Search workspace" className="m-auto w-[min(34rem,calc(100%-2rem))] rounded-2xl border bg-card p-0 text-foreground shadow-2xl backdrop:bg-black/35">
        <div className="flex items-center gap-3 border-b px-4 py-2">
          <Search className="size-5 shrink-0 text-muted-foreground" />
          <input autoFocus type="search" value={query} onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                event.preventDefault();
                searchDialog.current?.close();
              }
            }}
            placeholder="Search papers and tests" aria-label="Search papers and tests" className="h-9 min-w-0 flex-1 rounded-md bg-transparent px-1 text-sm" />
          <Button variant="ghost" size="icon" aria-label="Close search" onClick={() => searchDialog.current?.close()}><X className="size-4" /></Button>
        </div>
        <div className="workspace-scroll max-h-[55dvh] overflow-y-auto p-3">
          {matches.map((item) => historyRow(item, true))}
          {!matches.length && <p className="p-2 text-sm text-muted-foreground">{recentError || (recent ? "No matching papers or tests." : "Loading history…")}</p>}
        </div>
      </dialog>
      <dialog
        ref={settingsDialog}
        onClose={() => setWallpaperCrop(undefined)}
        aria-labelledby="wallpaper-settings-title"
        className="fixed inset-0 m-auto max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-lg overflow-auto rounded-2xl border border-white/50 bg-slate-100/95 p-0 text-slate-900 shadow-2xl backdrop-blur-xl backdrop:bg-slate-950/25 dark:border-white/15 dark:bg-neutral-900/95 dark:text-slate-100"
      >
        <div className="grid grid-cols-[1fr_auto_1fr] items-center border-b border-black/10 bg-white/45 px-4 py-3 dark:border-white/10 dark:bg-white/5">
          <button
            type="button"
            aria-label="Close settings"
            onClick={() => settingsDialog.current?.close()}
            className="group grid size-4 place-items-center rounded-full bg-[#ff5f57] text-black/70"
          >
            <X className="size-2.5 opacity-0 group-hover:opacity-100 group-focus-visible:opacity-100" />
          </button>
          <h2 id="wallpaper-settings-title" className="text-sm font-semibold">Settings</h2>
          <span aria-hidden="true" />
        </div>
        {wallpaperCrop ? (
          <div className="p-4 sm:p-6">
            <h3 className="mb-3 text-sm font-semibold">Crop Wallpaper</h3>
            <canvas
              ref={cropPreview}
              role="img"
              aria-label="Wallpaper crop preview"
              className="mx-auto block max-h-[44dvh] max-w-full rounded-lg bg-black/10"
            />
            <div className="mt-4 space-y-2">
              {([
                { key: "zoom", label: "Zoom", min: 1, max: 3, step: 0.01 },
                { key: "horizontal", label: "Horizontal", min: 0, max: 100, step: 1 },
                { key: "vertical", label: "Vertical", min: 0, max: 100, step: 1 },
              ] as const).map(({ key, label, min, max, step }) => (
                <label key={key} className="grid grid-cols-[5rem_1fr] items-center gap-2 text-xs">
                  {label}
                  <input
                    type="range"
                    className="w-full accent-blue-500"
                    min={min}
                    max={max}
                    step={step}
                    value={wallpaperCrop[key]}
                    onChange={(event) => setWallpaperCrop({ ...wallpaperCrop, [key]: event.currentTarget.valueAsNumber })}
                  />
                </label>
              ))}
            </div>
            {wallpaperError && <p className="mt-2 text-xs text-red-700 dark:text-red-300" role="status">{wallpaperError}</p>}
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" size="sm"
                onClick={() => {
                  setWallpaperCrop(undefined);
                  setWallpaperError("");
                }}
              >
                Cancel
              </Button>
              <Button size="sm"
                onClick={applyWallpaperCrop}
              >
                Set Wallpaper
              </Button>
            </div>
          </div>
        ) : (
          <fieldset className="p-4 sm:p-6">
            <legend className="sr-only">Wallpaper</legend>
            <h3 aria-hidden="true" className="mb-3 text-sm font-semibold">Wallpaper</h3>
            <div className="grid grid-cols-2 gap-3">
              {wallpaperOptions.map(({ id, name, background }) => (
                <div key={id} className="relative">
                <label className="block cursor-pointer text-xs font-medium">
                  <input
                    type="radio"
                    name="desktop-wallpaper"
                    className="peer sr-only"
                    checked={selectedWallpaper.id === id}
                    onChange={() => selectWallpaper(id)}
                  />
                  <span
                    className="mb-1.5 block aspect-video rounded-lg border border-black/10 bg-cover bg-center peer-checked:ring-2 peer-checked:ring-blue-500 peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-4"
                    style={{ backgroundImage: background }}
                  />
                  {name}
                </label>
                {id === "custom" && <Button
                  variant="ghost"
                  size="icon"
                  className="absolute right-2 top-2 size-7 rounded-md bg-black/60 text-white hover:bg-black/80 hover:text-white"
                  aria-label="Delete custom wallpaper"
                  aria-haspopup="dialog"
                  title="Delete custom wallpaper"
                  onClick={(event) => beginHistoryAction("delete", { kind: "wallpaper", id, title: name }, event.currentTarget)}
                ><Trash2 className="size-4" /></Button>}
                </div>
              ))}
            </div>
            <label className="group relative mt-4 inline-flex cursor-pointer items-center gap-2 rounded-md border border-black/10 bg-white px-3 py-1.5 text-xs font-medium shadow-sm hover:bg-slate-50 has-[:focus-visible]:ring-2 has-[:disabled]:cursor-wait has-[:disabled]:opacity-60 dark:border-white/15 dark:bg-white/10 dark:hover:bg-white/15">
              <ImagePlus className="size-4" aria-hidden="true" />
              {loadingWallpaper ? "Opening Photo…" : "Choose Photo…"}
              <input
                type="file"
                accept="image/*"
                className="sr-only"
                disabled={loadingWallpaper}
                onChange={(event) => {
                  const photo = event.currentTarget.files?.[0];
                  event.currentTarget.value = "";
                  if (photo) void chooseWallpaper(photo);
                }}
              />
            </label>
            {wallpaperError && <p className="mt-2 text-xs text-red-700 dark:text-red-300" role="status">{wallpaperError}</p>}
          </fieldset>
        )}
      </dialog>
      {!applicationOpen && <div className="mx-auto mt-[6vh] flex max-w-2xl flex-col items-center px-4 pb-12 sm:mt-[8vh]">
        <time className="desktop-glass-clock" aria-label={`Current local time ${clockText} ${dayPeriod}`} dateTime={now.toISOString()}>{clockText}</time>
      </div>}
      {windowState !== "closed" &&
      <main hidden={!applicationOpen} className={expanded ? "fixed inset-x-0 bottom-0 top-7 z-30 print:static" : "mx-auto max-w-7xl p-2 sm:px-4 sm:py-3 print:max-w-none print:p-0"}>
        <div className={"relative flex min-h-0 overflow-hidden dark:bg-[#1c1c1e] print:h-auto print:min-h-0 print:overflow-visible print:border-none print:bg-white print:shadow-none " + (expanded ? "h-full bg-white" : "h-[calc(100dvh-7.5rem)] rounded-[14px] border border-black/10 bg-white/90 shadow-[0_28px_70px_-20px_rgba(0,0,0,0.42)] dark:border-white/15 sm:rounded-2xl lg:min-h-[560px]")}>
          {drawer && !desktop && <button type="button" aria-label="Dismiss sidebar" className="absolute inset-0 z-20 bg-black/30 print:hidden" onClick={dismissSidebar} />}
          <aside id="workspace-history" aria-label="Workspace history"
            onKeyDown={(event) => { if (event.key === "Escape" && drawer) dismissSidebar(); }}
            className={"z-30 min-h-0 shrink-0 flex-col border-r border-black/[0.08] bg-[#f5f5f7]/95 backdrop-blur-2xl dark:border-white/10 dark:bg-[#232326]/95 print:hidden " + (desktop ? "flex transition-[width] duration-200 motion-reduce:transition-none " + (rail ? "w-14" : "w-64") : "workspace-drawer absolute inset-y-0 left-0 w-64 " + (drawer ? "flex" : "hidden"))}>
            <div className={"flex h-12 shrink-0 items-center border-b border-black/[0.08] dark:border-white/10 " + (sidebarOpen ? "gap-1.5 px-3" : "justify-center gap-1")}>
              {[
                { label: "Close window", color: "bg-[#ff5f57]", Icon: X, run: goHome },
                { label: "Minimize window", color: "bg-[#febc2e]", Icon: Minus, run: () => setWindowState("minimized") },
                { label: expanded ? "Restore window" : "Expand window", color: "bg-[#28c840]", Icon: Maximize2, run: () => setExpanded((value) => !value) },
              ].map(({ label, color, Icon, run }) => (
                <button key={label} type="button" aria-label={label} title={label} onClick={run} className={"group grid size-3 shrink-0 place-items-center rounded-full text-black/80 " + color}>
                  <Icon className="size-2 opacity-0 group-hover:opacity-100 group-focus-visible:opacity-100" />
                </button>
              ))}
              {!desktop && <Button ref={drawerClose} variant="ghost" size="icon" aria-label="Close sidebar" className="ml-auto size-7 shrink-0" onClick={dismissSidebar}><PanelLeft className="size-4" /></Button>}
            </div>
            <div className="space-y-0.5 px-2 pt-2">
              {[
                { label: "Search", Icon: Search, run: showSearch },
                { label: "New Upload", Icon: FilePlus2, run: newUpload },
              ].map(({ label, Icon, run }) => <button key={label} type="button" title={label} aria-label={label} onClick={run}
                className={"flex h-8 w-full items-center gap-2 rounded-lg text-[13px] hover:bg-black/5 dark:hover:bg-white/10 " + (sidebarOpen ? "px-2.5" : "justify-center")}>
                <Icon className="size-4 text-primary" />{sidebarOpen && label}
              </button>)}
            </div>
            {sidebarOpen && <div className="workspace-scroll flex-1 space-y-3 overflow-y-auto px-2 py-2">
              {recentError && <p className="px-2 text-xs text-muted-foreground" role="status">{recentError}</p>}
              {!recent && !recentError && <p className="px-2 text-xs text-muted-foreground">Loading history…</p>}
              {recent && !history.length && <p className="px-2 text-xs text-muted-foreground">No papers or tests yet.</p>}
              {historyGroups.map((group) => {
                const entries = history.filter((item) => item.group === group);
                return entries.length > 0 && <section key={group}>
                  <h2 className="sticky top-0 bg-[#f5f5f7] px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground dark:bg-[#232326]">{group}</h2>
                  {entries.map((item) => historyRow(item))}
                </section>;
              })}
            </div>}
            <div className="mt-auto border-t border-black/[0.07] p-2 dark:border-white/10">
              <button type="button" aria-label="Appearance & Wallpaper" title="Appearance & Wallpaper" onClick={() => settingsDialog.current?.showModal()}
                className={"flex h-10 w-full items-center gap-2 rounded-lg text-left hover:bg-black/5 dark:hover:bg-white/10 " + (sidebarOpen ? "px-2" : "justify-center")}>
                <img src={logo} alt="" className="size-7 shrink-0 rounded-md object-contain" />
                {sidebarOpen && <span className="truncate text-xs font-semibold">Her Victory</span>}
              </button>
            </div>
          </aside>
          <div inert={drawer && !desktop} className="flex min-h-0 min-w-0 flex-1 flex-col bg-white dark:bg-[#1c1c1e] print:block print:bg-white">
            <div className="flex h-12 shrink-0 items-center justify-between gap-2 border-b border-black/[0.08] px-3 dark:border-white/10 print:hidden sm:px-4">
              <div className="flex min-w-0 items-center gap-2">
                <Button ref={sidebarToggle} variant="ghost" size="icon" className="size-7 shrink-0" aria-label="Toggle sidebar" aria-expanded={sidebarOpen} aria-controls="workspace-history" onClick={toggleSidebar}><PanelLeft className="size-4" /></Button>
                <span className="truncate text-[13px] font-semibold">{paper?.filename ?? test?.title ?? results?.title ?? "TNPSC Prep"}</span>
              </div>
            </div>
            <div className={"workspace-scroll min-h-0 flex-1 space-y-5 overflow-y-auto px-4 pt-5 print:overflow-visible print:p-0 sm:px-7 sm:pt-6 " + (expanded ? "pb-24" : "pb-5 sm:pb-6")}>
              {error && <div role="alert" className="flex flex-wrap items-center gap-3 rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-destructive">
                {error}{location && <Button variant="outline" onClick={() => setRefresh((value) => value + 1)}>Reload status</Button>}
              </div>}
              {!location && <section className="mx-auto max-w-2xl space-y-4">
                <h1 className="text-3xl font-semibold">Upload a question paper</h1>
                <p className="text-muted-foreground">PDF, PNG, or JPEG · Up to 50 MB, 150 pages, and 300 questions</p>
                <PaperDropZone onFile={(selectedFile) => { setError(""); setFile(selectedFile); }} />
                {file && <div className="flex items-center gap-3 rounded-xl border bg-muted/40 p-2.5">
                  <FileText className="size-5 shrink-0 text-primary" />
                  <div className="min-w-0 flex-1"><p className="truncate text-sm font-medium">{file.name}</p><p className="text-xs tabular-nums text-muted-foreground">{file.size < 1024 ? file.size + " B" : file.size < 1048576 ? (file.size / 1024).toFixed(1) + " KB" : (file.size / 1048576).toFixed(1) + " MB"}</p></div>
                  <Button variant="ghost" size="icon" aria-label="Remove selected file" onClick={() => { setFile(undefined); setError(""); }}><X className="size-4" /></Button>
                </div>}
                <Button disabled={!file || busy} onClick={upload}>{busy ? "Uploading…" : "Upload & Extract"}</Button>
              </section>}
              {location?.kind === "paper" && paper && ["PENDING", "EXTRACTING"].includes(paper.extraction_status) &&
                <ExtractionActivity paper={paper} />}
              {location?.kind === "paper" && paper?.extraction_status === "FAILED" &&
                <section className="rounded-xl border bg-card p-5">
                  <h1 className="text-xl font-semibold">{paper.filename}</h1>
                  <p role="alert" className="my-3">{paper.error_message}</p>
                  <div className="flex flex-wrap gap-2">
                    <Button disabled={busy} onClick={() => void action(async () => {
                      await api(`/documents/${paper.document_id}/retry-extraction`, "POST");
                      setRefresh((value) => value + 1);
                    })}>Retry extraction</Button>
                    <Button variant="outline" onClick={() => open(null)}>Upload another paper</Button>
                  </div>
                </section>}
              {location?.kind === "paper" && paper?.extraction_status === "COMPLETED" &&
                <PaperReview key={paper.document_id} paper={paper} busy={busy} onRepair={() => void action(async () => {
                  await api(`/documents/${paper.document_id}/retry-extraction?repair_alignment=true`, "POST");
                  setRefresh((value) => value + 1);
                })} onQuestion={(question) => {
                  setPaper((current) => current?.document_id === paper.document_id
                    ? { ...current, questions: current.questions.map((item) => item.id === question.id ? question : item) }
                    : current);
                }} onStart={(minutes) => void action(async () => {
                  const created = await api<{ mock_test_id: string }>("/mock-tests", "POST",
                    { document_id: paper.document_id, duration_minutes: minutes });
                  open({ kind: "test", id: created.mock_test_id });
                })} />}
              {location?.kind === "test" && test && <Runner key={test.mock_test_id} test={test} onChange={setTest}
                onSubmit={() => open({ kind: "results", id: test.mock_test_id })} />}
              {location?.kind === "results" && results && <ReviewResults results={results} busy={busy}
                retry={() => void action(async () => {
                  await api(`/mock-tests/${results.mock_test_id}/retry-evaluation`, "POST");
                  setRefresh((value) => value + 1);
                })} />}
              {location && !paper && !test && !results && !error && <p role="status">Loading workspace…</p>}
            </div>
          </div>
        </div>
      </main>}
      <div className="print:hidden"><Dock
        items={dockItems}
        position="bottom"
        className="workspace-dock"
        ariaLabel="Her Victory navigation"
        activeItemId={activeDockItemId}
      /></div>
      </div>
    </div>
  );
}
