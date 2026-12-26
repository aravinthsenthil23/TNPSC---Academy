import { useMemo } from "react";
import DOMPurify from "dompurify";
import katex from "katex";
import "katex/dist/katex.min.css";

interface SafeMarkdownHtmlProps {
  markdown: string;
  className?: string;
}

function unescapeMathEntities(expr: string): string {
  return expr
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&amp;/g, "&");
}

function renderKatexInline(text: string): string {
  // Inline math $...$
  return text.replace(/\$([^$\n]+?)\$/g, (_, expr: string) => {
    try {
      return katex.renderToString(unescapeMathEntities(expr).trim(), {
        displayMode: false,
        throwOnError: false,
      });
    } catch {
      return `<code>${expr}</code>`;
    }
  });
}

function markdownToHtml(md: string): string {
  if (!md) return "";
  const escaped = md
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

  // Code blocks ```...```
  const codeBlocks: string[] = [];
  let text = escaped.replace(/```(\w*)\n([\s\S]*?)```/g, (_, _lang: string, code: string) => {
    const idx = codeBlocks.length;
    codeBlocks.push(
      `<pre class="my-2 overflow-x-auto rounded-md bg-slate-900 p-3 text-xs text-slate-100"><code>${code}</code></pre>`
    );
    return `@@CODEBLOCK_${idx}@@`;
  });

  // Extract block math $$...$$ before line-splitting so multi-line KaTeX HTML isn't wrapped in <p>
  const mathBlocks: string[] = [];
  text = text.replace(/\$\$([\s\S]+?)\$\$/g, (_, expr: string) => {
    const idx = mathBlocks.length;
    let rendered: string;
    try {
      rendered = katex.renderToString(unescapeMathEntities(expr).trim(), {
        displayMode: true,
        throwOnError: false,
      });
    } catch {
      rendered = `<code>${expr}</code>`;
    }
    mathBlocks.push(`<div class="my-2 overflow-x-auto">${rendered}</div>`);
    return `\n@@MATHBLOCK_${idx}@@\n`;
  });

  // Render inline KaTeX before inline markdown
  text = renderKatexInline(text);

  const lines = text.split("\n");
  const htmlLines: string[] = [];
  let inList = false;
  let inTable = false;

  const flushList = () => {
    if (inList) {
      htmlLines.push("</ul>");
      inList = false;
    }
  };
  const flushTable = () => {
    if (inTable) {
      htmlLines.push("</tbody></table></div>");
      inTable = false;
    }
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const trimmed = line.trim();

    if (trimmed.startsWith("@@CODEBLOCK_") || trimmed.startsWith("@@MATHBLOCK_")) {
      flushList();
      flushTable();
      htmlLines.push(trimmed);
      continue;
    }

    // Markdown table row
    if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
      flushList();
      const cells = trimmed
        .slice(1, -1)
        .split("|")
        .map((c) => c.trim());
      if (cells.every((c) => /^[-:]+$/.test(c))) {
        continue;
      }
      if (!inTable) {
        inTable = true;
        htmlLines.push(
          '<div class="my-2 overflow-x-auto"><table class="w-full border-collapse border border-slate-200 dark:border-slate-700 text-xs"><thead><tr>'
        );
        cells.forEach((c) =>
          htmlLines.push(
            `<th class="border border-slate-200 dark:border-slate-700 bg-slate-100 dark:bg-slate-800 px-2.5 py-1.5 text-left font-semibold">${c}</th>`
          )
        );
        htmlLines.push("</tr></thead><tbody>");
      } else {
        htmlLines.push("<tr>");
        cells.forEach((c) =>
          htmlLines.push(
            `<td class="border border-slate-200 dark:border-slate-700 px-2.5 py-1.5">${c}</td>`
          )
        );
        htmlLines.push("</tr>");
      }
      continue;
    } else {
      flushTable();
    }

    if (/^###\s+/.test(trimmed)) {
      flushList();
      htmlLines.push(`<h3 class="mt-3 mb-1 text-sm font-semibold">${trimmed.slice(4)}</h3>`);
    } else if (/^##\s+/.test(trimmed)) {
      flushList();
      htmlLines.push(`<h2 class="mt-3 mb-1 text-base font-semibold">${trimmed.slice(3)}</h2>`);
    } else if (/^#\s+/.test(trimmed)) {
      flushList();
      htmlLines.push(`<h1 class="mt-3 mb-1 text-lg font-bold">${trimmed.slice(2)}</h1>`);
    } else if (/^[-*]\s+/.test(trimmed) || /^\d+\.\s+/.test(trimmed)) {
      if (!inList) {
        htmlLines.push('<ul class="my-1.5 list-disc pl-5 space-y-1">');
        inList = true;
      }
      const itemText = trimmed.replace(/^([-*]|\d+\.)\s+/, "");
      htmlLines.push(`<li>${itemText}</li>`);
    } else if (!trimmed) {
      flushList();
      htmlLines.push('<div class="h-1.5"></div>');
    } else {
      flushList();
      htmlLines.push(`<p class="my-1 leading-relaxed">${trimmed}</p>`);
    }
  }
  flushList();
  flushTable();

  let joined = htmlLines.join("\n");
  // Bold, italic, inline code, inline citation badges [1]
  joined = joined
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/`([^`]+)`/g, '<code class="rounded bg-slate-200 dark:bg-slate-800 px-1 py-0.5 text-xs">$1</code>')
    .replace(
      /\[(\d{1,2})\]/g,
      '<span class="mx-0.5 inline-flex items-center rounded bg-indigo-100 dark:bg-indigo-950 px-1.5 py-0.5 text-[11px] font-semibold text-indigo-700 dark:text-indigo-300">[$1]</span>'
    );

  codeBlocks.forEach((block, idx) => {
    joined = joined.replace(`@@CODEBLOCK_${idx}@@`, block);
  });
  mathBlocks.forEach((block, idx) => {
    joined = joined.replace(`@@MATHBLOCK_${idx}@@`, block);
  });

  return joined;
}

export function SafeMarkdownHtml({ markdown, className = "" }: SafeMarkdownHtmlProps) {
  const sanitized = useMemo(() => {
    const rawHtml = markdownToHtml(markdown);
    return DOMPurify.sanitize(rawHtml, {
      ALLOWED_TAGS: [
        "h1", "h2", "h3", "p", "div", "span", "strong", "em", "code", "pre",
        "ul", "ol", "li", "table", "thead", "tbody", "tr", "th", "td", "br",
        "math", "semantics", "mrow", "mi", "mo", "mn", "msup", "msub", "mfrac", "annotation",
      ],
      ALLOWED_ATTR: ["class", "style", "aria-hidden", "encoding"],
    });
  }, [markdown]);

  return (
    <div
      className={`prose-sm max-w-none break-words text-sm text-slate-800 dark:text-slate-100 ${className}`}
      dangerouslySetInnerHTML={{ __html: sanitized }}
    />
  );
}
