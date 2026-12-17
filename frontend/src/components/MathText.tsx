import { useEffect, useRef } from "react";
import katex from "katex";
import "katex/dist/katex.min.css";

interface KaTeXSpanProps {
  math: string;
  displayMode?: boolean;
}

function normalizeMathForKaTeX(raw: string): string {
  return raw
    .replace(/\^(\d+)/g, "^{$1}")
    .replace(/!=/g, "\\neq ")
    .replace(/>=/g, "\\ge ")
    .replace(/<=/g, "\\le ")
    .replace(/−/g, "-")
    .replace(/\s*\*\s*/g, " \\cdot ");
}

function KaTeXSpan({ math, displayMode = false }: KaTeXSpanProps) {
  const ref = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (!ref.current) return;
    try {
      katex.render(normalizeMathForKaTeX(math), ref.current, {
        displayMode,
        throwOnError: false,
        strict: false,
      });
    } catch {
      if (ref.current) {
        ref.current.textContent = math;
      }
    }
  }, [math, displayMode]);

  return (
    <span
      ref={ref}
      className={
        displayMode
          ? "block my-2 overflow-x-auto py-1"
          : "inline-block align-baseline mx-0.5 max-w-full overflow-x-auto"
      }
    />
  );
}

/**
 * Safely renders prose containing $$...$$, \[...\], $...$, \(...\), `...`, and **bold**
 * using KaTeX DOM refs without ever injecting raw HTML from LLM responses.
 */
export function MathText({
  text,
  className = "",
  forceMath = false,
}: {
  text: string;
  className?: string;
  forceMath?: boolean;
}) {
  if (forceMath) {
    return (
      <span className={`inline-block max-w-full overflow-x-auto align-middle ${className}`}>
        <KaTeXSpan math={text} />
      </span>
    );
  }

  const tokenRegex =
    /(\$\$[^$]+\$\$|\\\[[\s\S]+?\\\]|\$[^$\n]+\$|\\\([^\n]+?\\\)|`[^`\n]+`|\*\*[^*\n]+\*\*)/g;
  const parts = text.split(tokenRegex);

  return (
    <span className={`whitespace-pre-wrap break-words ${className}`}>
      {parts.map((part, idx) => {
        if (!part) return null;
        if (
          (part.startsWith("$$") && part.endsWith("$$")) ||
          (part.startsWith("\\[") && part.endsWith("\\]"))
        ) {
          return <KaTeXSpan key={idx} math={part.slice(2, -2)} displayMode />;
        }
        if (
          (part.startsWith("$") && part.endsWith("$")) ||
          (part.startsWith("\\(") && part.endsWith("\\)"))
        ) {
          const inner = part.startsWith("$") ? part.slice(1, -1) : part.slice(2, -2);
          return <KaTeXSpan key={idx} math={inner} />;
        }
        if (part.startsWith("`") && part.endsWith("`")) {
          const inner = part.slice(1, -1);
          const looksLikeMath = /[=+\-*/^()0-9]/.test(inner) && !inner.includes("http");
          if (looksLikeMath) {
            return (
              <span
                key={idx}
                className="inline-flex items-center rounded-md border border-indigo-200 bg-indigo-50/80 px-1.5 py-0.5 text-indigo-950 font-medium"
              >
                <KaTeXSpan math={inner} />
              </span>
            );
          }
          return (
            <code
              key={idx}
              className="rounded border border-slate-200 bg-slate-100 px-1.5 py-0.5 text-[0.85em] font-mono text-slate-800"
            >
              {inner}
            </code>
          );
        }
        if (part.startsWith("**") && part.endsWith("**")) {
          return (
            <strong key={idx} className="font-semibold text-slate-900">
              {part.slice(2, -2)}
            </strong>
          );
        }
        return <span key={idx}>{part}</span>;
      })}
    </span>
  );
}
