import { Blocks, CheckCircle2, XCircle } from "lucide-react";
import type { VisualizationSpec } from "../types";

interface ConcreteObjectsSVGProps {
  spec: VisualizationSpec;
}

export function ConcreteObjectsSVG({ spec }: ConcreteObjectsSVGProps) {
  const leftItems = spec.left_items.length > 0 ? spec.left_items : ["Factor A", "×", "Factor B"];
  const rightItems = spec.right_items.length > 0 ? spec.right_items : ["Target"];

  return (
    <figure className="forced-border rounded-xl border border-indigo-200 bg-white p-4 shadow-sm space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Blocks className="h-4 w-4 text-indigo-700" aria-hidden="true" />
          <span className="text-xs font-semibold uppercase tracking-wide text-indigo-800">
            {spec.title || "Concrete Factor Blocks"}
          </span>
        </div>
        <span
          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold border ${
            spec.is_balanced
              ? "bg-emerald-50 text-emerald-800 border-emerald-200"
              : "bg-amber-50 text-amber-900 border-amber-200"
          }`}
        >
          {spec.is_balanced ? (
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span>{spec.is_balanced ? "Valid Structure" : "Rule Violation"}</span>
        </span>
      </div>

      <svg
        role="img"
        aria-label={`${spec.title}: Left blocks ${leftItems.join(" ")}, Right target ${rightItems.join(" ")}`}
        viewBox="0 0 400 124"
        className="w-full max-w-md mx-auto block"
      >
        <title>{spec.title || "Concrete Factor Blocks"}</title>
        {/* Left Factor Group */}
        <rect
          x="8"
          y="16"
          width="216"
          height="92"
          rx="12"
          fill="#eef2ff"
          stroke="#4f46e5"
          strokeWidth="1.5"
        />
        <text x="116" y="33" textAnchor="middle" fontSize="10" fontWeight="600" fill="#3730a3">
          PRODUCT FACTORS
        </text>

        {leftItems.slice(0, 3).map((item, idx) => {
          const isOp = item === "×" || item === "+" || item === "-";
          const x = idx === 0 ? 18 : idx === 1 ? 94 : 134;
          const w = isOp ? 30 : 72;
          return (
            <g key={idx}>
              <rect
                x={x}
                y="46"
                width={w}
                height="46"
                rx="8"
                fill={isOp ? "#ffffff" : "#4338ca"}
                stroke={isOp ? "#c7d2fe" : "#312e81"}
                strokeWidth="1.5"
              />
              <text
                x={x + w / 2}
                y="74"
                textAnchor="middle"
                fontSize="12"
                fontWeight="700"
                fill={isOp ? "#312e81" : "#ffffff"}
              >
                {item.length > 10 ? `${item.slice(0, 10)}…` : item}
              </text>
            </g>
          );
        })}

        {/* Connector */}
        <text x="242" y="72" textAnchor="middle" fontSize="20" fontWeight="700" fill="#4338ca">
          =
        </text>

        {/* Right Target Box */}
        <rect
          x="260"
          y="16"
          width="132"
          height="92"
          rx="12"
          fill={spec.is_balanced ? "#ecfdf5" : "#fff1f2"}
          stroke={spec.is_balanced ? "#047857" : "#be123c"}
          strokeWidth="1.5"
        />
        <text
          x="326"
          y="33"
          textAnchor="middle"
          fontSize="10"
          fontWeight="600"
          fill={spec.is_balanced ? "#065f46" : "#881337"}
        >
          TARGET VALUE
        </text>
        {rightItems.slice(0, 2).map((item, idx) => (
          <text
            key={idx}
            x="326"
            y={64 + idx * 20}
            textAnchor="middle"
            fontSize="12"
            fontWeight="700"
            fill={spec.is_balanced ? "#065f46" : "#9f1239"}
          >
            {item}
          </text>
        ))}
      </svg>

      {spec.highlight_action && (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-950">
          {spec.highlight_action}
        </p>
      )}
      {spec.caption && (
        <figcaption className="text-xs text-slate-600">{spec.caption}</figcaption>
      )}
    </figure>
  );
}
