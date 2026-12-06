import { useMemo } from "react";
import DOMPurify from "dompurify";
import katex from "katex";
import "katex/dist/katex.min.css";

interface SafeRichHtmlProps {
  htmlContent: string | null | undefined;
  className?: string;
}

function renderLatexExpressions(raw: string): string {
  // Render display math $$...$$ first, then inline $...$ safely
  const withDisplay = raw.replace(/\$\$([\s\S]+?)\$\$/g, (_match, expr: string) => {
    try {
      return katex.renderToString(expr.trim(), { displayMode: true, throwOnError: false });
    } catch {
      return expr;
    }
  });
  return withDisplay.replace(/(?<!\$)\$([^$\n]+?)\$(?!\$)/g, (_match, expr: string) => {
    try {
      return katex.renderToString(expr.trim(), { displayMode: false, throwOnError: false });
    } catch {
      return expr;
    }
  });
}

export function SafeRichHtml({ htmlContent, className = "" }: SafeRichHtmlProps) {
  const sanitizedHtml = useMemo(() => {
    if (!htmlContent) return "";
    const withMath = renderLatexExpressions(htmlContent);
    return DOMPurify.sanitize(withMath, {
      USE_PROFILES: { html: true, mathMl: true },
      FORBID_TAGS: ["script", "iframe", "object", "embed", "style"],
      FORBID_ATTR: ["onerror", "onload", "onclick", "onmouseover"],
    });
  }, [htmlContent]);

  return (
    <div
      className={`prose prose-slate max-w-none dark:prose-invert prose-headings:font-semibold prose-table:border prose-td:border prose-td:p-2 prose-th:border prose-th:bg-muted/50 prose-th:p-2 ${className}`}
      dangerouslySetInnerHTML={{ __html: sanitizedHtml }}
    />
  );
}

