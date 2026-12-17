import { useState } from "react";
import { CheckCircle2, Scale, XCircle } from "lucide-react";
import type { VisualizationSpec } from "../types";

interface BalanceScaleSVGProps {
  spec: VisualizationSpec;
  interactive?: boolean;
}

export function BalanceScaleSVG({ spec, interactive = false }: BalanceScaleSVGProps) {
  const [simulatedEqualOp, setSimulatedEqualOp] = useState<boolean | null>(null);

  const effectiveBalanced =
    simulatedEqualOp !== null ? simulatedEqualOp : spec.is_balanced;
  const leftLabel = spec.left_side || "Left Side";
  const rightLabel =
    simulatedEqualOp === true
      ? spec.right_side?.replace(/\s*\(unchanged\)/i, " ÷ op") || "Right Side (matched)"
      : spec.right_side || "Right Side";

  const beamTransform = effectiveBalanced ? "rotate(0 190 82)" : "rotate(10 190 82)";

  return (
    <figure className="forced-border rounded-xl border border-indigo-200 bg-white p-4 shadow-sm space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Scale className="h-4 w-4 text-indigo-700" aria-hidden="true" />
          <span className="text-xs font-semibold uppercase tracking-wide text-indigo-800">
            {spec.title || "Equation Balance Scale"}
          </span>
        </div>
        <span
          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold border ${
            effectiveBalanced
              ? "bg-emerald-50 text-emerald-800 border-emerald-200"
              : "bg-rose-50 text-rose-800 border-rose-200"
          }`}
        >
          {effectiveBalanced ? (
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span>{effectiveBalanced ? "Balanced (=)" : "Unbalanced (≠)"}</span>
        </span>
      </div>

      <svg
        role="img"
        aria-label={`${spec.title}: Left pan shows ${leftLabel}, right pan shows ${rightLabel}. ${
          effectiveBalanced
            ? "Scale is level because both sides received the same valid operation."
            : "Scale is tilted because the left side changed without matching the right side."
        }`}
        viewBox="0 0 380 185"
        className="w-full max-w-md mx-auto block"
      >
        <title>{spec.title || "Equation Balance Scale"}</title>
        {/* Base & Support Pillar */}
        <rect x="125" y="160" width="130" height="10" rx="5" fill="#312e81" />
        <rect x="184" y="82" width="12" height="80" rx="3" fill="#4338ca" />
        <polygon points="172,160 208,160 196,144 184,144" fill="#3730a3" />
        <circle cx="190" cy="82" r="8" fill="#4f46e5" stroke="#ffffff" strokeWidth="2.5" />

        {/* Beam & Pans */}
        <g transform={beamTransform}>
          <line
            x1="56"
            y1="82"
            x2="324"
            y2="82"
            stroke={effectiveBalanced ? "#4338ca" : "#be123c"}
            strokeWidth="5"
            strokeLinecap="round"
          />

          {/* Left Pan */}
          <line x1="68" y1="82" x2="44" y2="118" stroke="#64748b" strokeWidth="2" />
          <line x1="68" y1="82" x2="92" y2="118" stroke="#64748b" strokeWidth="2" />
          <text x="68" y="72" textAnchor="middle" fontSize="10" fontWeight="600" fill="#475569">
            LEFT PAN
          </text>
          <rect
            x="16"
            y="118"
            width="104"
            height="32"
            rx="8"
            fill="#eef2ff"
            stroke="#4338ca"
            strokeWidth="2"
          />
          <text
            x="68"
            y="138"
            textAnchor="middle"
            fontSize="12"
            fontWeight="700"
            fill="#1e1b4b"
          >
            {leftLabel.length > 14 ? `${leftLabel.slice(0, 14)}…` : leftLabel}
          </text>

          {/* Right Pan */}
          <line x1="312" y1="82" x2="288" y2="118" stroke="#64748b" strokeWidth="2" />
          <line x1="312" y1="82" x2="336" y2="118" stroke="#64748b" strokeWidth="2" />
          <text x="312" y="72" textAnchor="middle" fontSize="10" fontWeight="600" fill="#475569">
            RIGHT PAN
          </text>
          <rect
            x="256"
            y="118"
            width="112"
            height="32"
            rx="8"
            fill={effectiveBalanced ? "#eef2ff" : "#fff1f2"}
            stroke={effectiveBalanced ? "#4338ca" : "#be123c"}
            strokeWidth="2"
          />
          <text
            x="312"
            y="138"
            textAnchor="middle"
            fontSize="11"
            fontWeight="700"
            fill={effectiveBalanced ? "#1e1b4b" : "#881337"}
          >
            {rightLabel.length > 17 ? `${rightLabel.slice(0, 17)}…` : rightLabel}
          </text>
        </g>

        {/* Equality Indicator */}
        <circle
          cx="190"
          cy="34"
          r="18"
          fill={effectiveBalanced ? "#ecfdf5" : "#fff1f2"}
          stroke={effectiveBalanced ? "#047857" : "#be123c"}
          strokeWidth="2"
        />
        <text
          x="190"
          y="40"
          textAnchor="middle"
          fontSize="16"
          fontWeight="700"
          fill={effectiveBalanced ? "#047857" : "#be123c"}
        >
          {effectiveBalanced ? "=" : "≠"}
        </text>
      </svg>

      {interactive && (
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <span className="text-[11px] font-semibold text-slate-600">Test balance:</span>
          <button
            type="button"
            onClick={() => setSimulatedEqualOp(false)}
            className={`rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition-colors ${
              simulatedEqualOp === false
                ? "border-rose-400 bg-rose-50 text-rose-900"
                : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
            }`}
          >
            Change left side only
          </button>
          <button
            type="button"
            onClick={() => setSimulatedEqualOp(true)}
            className={`rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition-colors ${
              simulatedEqualOp === true
                ? "border-emerald-500 bg-emerald-50 text-emerald-900"
                : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
            }`}
          >
            Apply same op to BOTH sides
          </button>
        </div>
      )}

      {spec.highlight_action && (
        <p className="rounded-lg border border-indigo-100 bg-indigo-50/70 px-3 py-2 text-xs font-medium text-indigo-950">
          {simulatedEqualOp === true
            ? "Level! Applying the same non-zero operation to both pans preserves equality."
            : spec.highlight_action}
        </p>
      )}
      {spec.caption && (
        <figcaption className="text-xs text-slate-600">{spec.caption}</figcaption>
      )}
    </figure>
  );
}
