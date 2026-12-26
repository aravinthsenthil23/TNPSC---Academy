import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Check, House, Moon, Sun, UploadCloud, X, Minus, Maximize2 } from "lucide-react";
import { Dock, type DockItemConfig } from "@/components/ui/dock";
import { api, type Paper, type Results, type Test } from "@/features/paper-tests/api";
import { PaperReview } from "@/features/paper-tests/PaperReview";
import { ReviewResults } from "@/features/paper-tests/ReviewResults";
import { Runner } from "@/features/paper-tests/Runner";
import wallpaper from "@/assets/her-victory-wallpaper.svg";
import logo from "@/assets/her-victory-logo.png";
import { useTheme } from "@/contexts/ThemeContext";

type Location = { kind: "paper" | "test" | "results"; id: string } | null;
const steps = ["Upload", "Questions", "Mock Test", "Verification Results"];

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
  const [location, setLocation] = useState<Location>(initialLocation);
  const [applicationOpen, setApplicationOpen] = useState(() => initialLocation() !== null);
  const [expanded, setExpanded] = useState(false);
  const [now, setNow] = useState(() => new Date());
  const [paper, setPaper] = useState<Paper>();
  const [test, setTest] = useState<Test>();
  const [results, setResults] = useState<Results>();
  const [file, setFile] = useState<File>();
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [recent, setRecent] = useState<{ documents: Paper[]; mock_tests: Test[] }>();
  const [recentOpen, setRecentOpen] = useState(false);
  const [recentError, setRecentError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const currentStep = location?.kind === "results" ? 3 : location?.kind === "test" ? 2 :
    paper?.extraction_status === "COMPLETED" ? 1 : 0;
  const activeDockItemId = applicationOpen ? "app" : "home";

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const clockText = new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit", hour12: false }).format(now);

  function open(next: Location) {
    setError(""); setPaper(undefined); setTest(undefined); setResults(undefined); setRecentOpen(false);
    if (next) setApplicationOpen(true);
    setLocation(next);
    window.history.replaceState({}, "", next ? `/?${next.kind}=${encodeURIComponent(next.id)}` : "/");
  }

  function goHome() {
    open(null);
    setApplicationOpen(false);
  }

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
          if (["SUBMITTED", "EVALUATING"].includes(data.status)) timer = window.setTimeout(poll, 1200);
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

  async function fetchRecent() {
    const data = await api<NonNullable<typeof recent>>("/mock-tests");
    setRecent(data);
    return data;
  }

  function loadRecent() {
    const shouldOpen = !recentOpen;
    setRecentOpen(shouldOpen);
    if (!shouldOpen) return;
    setRecentError("");
    void fetchRecent().catch(() => setRecentError("Could not load recent tests."));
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
      label: "Open Her Victory",
      icon: <img src={logo} alt="" className="h-5 w-8 rounded-sm bg-black object-contain" />,
      tileGradientClass: "from-sky-400 to-blue-600",
      onSelect: () => {
        setApplicationOpen(true);
        setError("");
      },
    },
  ];

  return (
    <div
      className="relative isolate min-h-screen bg-cover bg-center bg-fixed text-foreground [font-family:Inter,'Noto_Sans_Tamil',system-ui,sans-serif]"
      style={{
        backgroundColor: "#0b79b7",
        backgroundImage: `url("${wallpaper}")`,
      }}
    >
      <div aria-hidden="true" className={`pointer-events-none absolute inset-0 z-0 ${theme === "dark" ? "bg-slate-950/60" : "bg-slate-950/15"}`} />
      <div className="relative z-10 min-h-screen pb-28">
      <header className="sticky top-0 z-30 flex h-9 items-center justify-between border-b border-white/20 bg-white/75 px-3 text-xs text-slate-900 shadow-sm backdrop-blur-2xl backdrop-saturate-150 dark:bg-neutral-900/75 dark:text-white print:hidden sm:px-5">
        <div className="flex items-center gap-2"><button type="button" onClick={() => setApplicationOpen(true)} className="flex items-center gap-2 font-semibold"><img src={logo} alt="Her Victory logo" className="h-5 w-9 rounded-sm bg-black object-contain"/>Her Victory</button>{applicationOpen && <span className="hidden text-slate-500 sm:inline">Workspace　 Paper　 View　 Window</span>}</div>
        <div className="flex items-center gap-1 sm:gap-2"><time aria-label={`Current local time ${now.toLocaleTimeString()}`} dateTime={now.toISOString()} className="hidden font-medium tabular-nums text-slate-700 dark:text-slate-200 sm:inline">{clockText}</time><Button variant="ghost" size="sm" aria-label="Quick switcher (Command or Control K)" onClick={() => setApplicationOpen(true)}>⌘ K</Button><Button variant="ghost" size="icon" aria-label={`Switch to ${theme === "light" ? "dark" : "light"} mode`} onClick={toggleTheme}>{theme === "light" ? <Moon className="h-4 w-4"/> : <Sun className="h-4 w-4"/>}</Button></div>
      </header>
      {!applicationOpen && <div className="mx-auto mt-[6vh] flex max-w-2xl flex-col items-center px-4 pb-12 sm:mt-[8vh]">
        <time className="desktop-glass-clock" aria-label={`Current local time ${now.toLocaleTimeString()}`} dateTime={now.toISOString()}>{clockText}</time>
      </div>}
      {applicationOpen && <>
      <main className={`mx-auto px-3 py-3 transition-[max-width] sm:px-6 sm:py-5 ${expanded ? "max-w-none" : "max-w-6xl"}`}>
        <div className="overflow-hidden rounded-[18px] border border-black/[0.08] bg-white/95 shadow-[0_28px_80px_-36px_rgba(15,23,42,0.5),inset_0_1px_0_rgba(255,255,255,0.65)] dark:border-white/[0.12] dark:bg-[#1c1c1e] print:border-none print:bg-white print:shadow-none">
        <div className="flex min-h-[52px] flex-wrap items-center justify-between gap-2 border-b border-black/[0.08] bg-white/75 px-3 backdrop-blur-2xl dark:border-white/[0.12] dark:bg-neutral-900/75 print:hidden sm:px-4">
          <div className="flex shrink-0 items-center gap-1.5"><button type="button" aria-label="Close window" onClick={goHome} className="group flex size-3.5 items-center justify-center rounded-full bg-[#ff5f57] text-black/60"><X className="hidden size-2 group-hover:block"/></button><button type="button" aria-label="Minimize window" onClick={goHome} className="group flex size-3.5 items-center justify-center rounded-full bg-[#febc2e] text-black/60"><Minus className="hidden size-2 group-hover:block"/></button><button type="button" aria-label={expanded ? "Restore window" : "Expand window"} onClick={() => setExpanded((value) => !value)} className="group flex size-3.5 items-center justify-center rounded-full bg-[#28c840] text-black/60"><Maximize2 className="hidden size-2 group-hover:block"/></button><button type="button" aria-label="Her Victory home" className="ml-2 text-left" onClick={goHome}>
          <span className="flex items-center gap-2 font-semibold"><img src={logo} alt="" className="h-5 w-9 rounded-sm bg-black object-contain"/>Her Victory</span>
            <span className="block text-xs font-normal text-muted-foreground">TNPSC Prep</span>
          </button></div>
          <ol className="order-last flex w-full items-center gap-2 overflow-x-auto text-[11px] sm:order-none sm:w-auto sm:gap-3 sm:text-xs">
            {steps.map((step, index) => <li key={step} aria-current={currentStep === index ? "step" : undefined}
              className={`shrink-0 rounded-lg px-2 py-1 ${currentStep === index ? "bg-blue-500/10 font-semibold text-primary" : "text-muted-foreground"}`}>{index < currentStep && <Check className="mr-1 inline size-3"/>}{index + 1}. {step}</li>)}
          </ol>
          <Button variant="outline" aria-expanded={recentOpen} onClick={loadRecent}>Recent Tests</Button>
        </div>
        <div className="min-h-[62vh] space-y-5 p-4 sm:p-7">
        {recentOpen && <section className="rounded-xl border bg-card p-4 print:hidden" aria-label="Recent tests and papers">
          {recentError && <p role="alert">{recentError}</p>}
          {!recent && !recentError && <p role="status">Loading recent tests…</p>}
          {recent && <>
            {!recent.mock_tests.length && !recent.documents.length && <p className="text-sm text-muted-foreground">No recent papers or tests.</p>}
            {recent.mock_tests.map((item) => <button type="button" className="block w-full rounded p-2 text-left hover:bg-muted" key={item.mock_test_id}
              onClick={() => open({ kind: item.status === "IN_PROGRESS" ? "test" : "results", id: item.mock_test_id })}>
              {item.title} · {item.status.replaceAll("_", " ").toLowerCase()}</button>)}
            {recent.documents.map((item) => <button type="button" className="block w-full rounded p-2 text-left hover:bg-muted" key={item.document_id}
              onClick={() => open({ kind: "paper", id: item.document_id })}>{item.filename} · Uploaded paper</button>)}
          </>}
        </section>}
        {error && <div role="alert" className="flex flex-wrap items-center gap-3 rounded-lg border border-rose-200 bg-rose-50 p-3 text-rose-900">
          {error}{location && <Button variant="outline" onClick={() => setRefresh((value) => value + 1)}>Reload status</Button>}
        </div>}
        {!location && <section className="mx-auto max-w-2xl space-y-4">
          <h1 className="text-3xl font-semibold">Upload a question paper</h1>
          <p className="text-muted-foreground">PDF, PNG, or JPEG · Up to 50 MB, 150 pages, and 300 questions</p>
          <label className={`block cursor-pointer rounded-2xl border-2 border-dashed p-8 text-center transition-colors ${dragging ? "border-primary bg-accent/20" : "border-border bg-card hover:border-primary/50"}`}
            onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => { event.preventDefault(); setDragging(false); setError(""); setFile(event.dataTransfer.files[0]); }}>
            <span className="mx-auto mb-3 flex size-12 items-center justify-center rounded-2xl bg-blue-500/10 text-primary"><UploadCloud className="size-6"/></span>
            <span className="mb-3 block font-medium">{file?.name || "Drop a paper here or choose a file"}</span>
            <span className="mb-4 block text-sm text-muted-foreground">PDF, PNG, or JPEG · Up to 50 MB, 150 pages, and 300 questions</span>
            <span className="inline-flex rounded-lg bg-blue-500 px-4 py-2 text-sm font-medium text-white shadow-sm">Choose File</span>
            <input className="sr-only" type="file" aria-label="Choose question paper" accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
              onChange={(event) => { setError(""); setFile(event.target.files?.[0]); }} />
          </label>
          <Button disabled={!file || busy} onClick={upload}>{busy ? "Uploading…" : "Upload & Extract"}</Button>
        </section>}
        {location?.kind === "paper" && paper && paper.extraction_status !== "COMPLETED" &&
          <section className="rounded-xl border bg-card p-5">
            <h1 className="text-xl font-semibold">{paper.filename}</h1>
            {paper.extraction_status === "FAILED" ? <>
              <p role="alert" className="my-3">{paper.error_message}</p><Button onClick={() => open(null)}>Upload another paper</Button>
            </> : <div role="status" className="mt-3 space-y-2">
              <p>Extracting page {paper.processed_pages} of {paper.total_pages}… · {paper.extracted_count} questions</p>
              <div className="h-2 overflow-hidden rounded-full bg-muted"><div className="h-full rounded-full bg-primary transition-all" style={{ width: `${Math.min(100, paper.processed_pages / (paper.total_pages || 1) * 100)}%` }}/></div>
              <p className="text-sm text-muted-foreground">{paper.warnings.length ? `${paper.warnings.length} extraction notes` : "Detecting Tamil and English text…"}</p>
              {!!paper.warnings.length && <details className="text-sm"><summary className="cursor-pointer">Extraction activity</summary><ul className="mt-2 list-disc space-y-1 pl-5">{paper.warnings.map((warning, i) => <li key={i}>{warning}</li>)}</ul></details>}
            </div>}
          </section>}
        {location?.kind === "paper" && paper?.extraction_status === "COMPLETED" &&
          <PaperReview key={paper.document_id} paper={paper} busy={busy} onQuestion={(question) => {
            setPaper({ ...paper, questions: paper.questions.map((item) => item.id === question.id ? question : item) });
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
      </main>
      </>}
      <Dock
        items={dockItems}
        position="bottom"
        ariaLabel="Her Victory navigation"
        activeItemId={activeDockItemId}
      />
      </div>
    </div>
  );
}
