"use client";

import { motion, useReducedMotion } from "framer-motion";
import { ringPath, seedFrom } from "@/lib/contour";
import { riskColor } from "@/lib/meta";

const RINGS = 10;

/**
 * Risk skoru, bir tepenin eş yükselti çizgileri gibi çizilir: her halka 10 puan.
 * Skor yükseldikçe zirveye doğru daha çok halka "yanar".
 */
export function RiskDial({ score, label, seed = "atlas", size = 220 }: { score: number; label: string; seed?: string; size?: number }) {
  const reduce = useReducedMotion();
  const color = riskColor(score);
  const s = seedFrom(seed);
  const c = 100;
  const lit = Math.round(score / 10);

  return (
    <figure className="relative shrink-0" style={{ width: size, height: size }} aria-label={`Risk skoru 100 üzerinden ${score}, seviye ${label}`}>
      <svg viewBox="0 0 200 200" className="h-full w-full overflow-visible" aria-hidden>
        {Array.from({ length: RINGS }, (_, i) => {
          const r = 94 - i * 7.6;
          const active = i < lit;
          return (
            <motion.path
              key={i}
              d={ringPath(c + Math.sin(i * 0.9 + s) * i * 0.9, c + Math.cos(i * 0.7 + s) * i * 0.7, r, s + i * 0.37, 0.05 + i * 0.004)}
              fill={active && i === lit - 1 ? `color-mix(in srgb, ${color} 10%, transparent)` : "none"}
              stroke={active ? color : "var(--color-line-strong)"}
              strokeWidth={active ? 1.6 : 1}
              strokeOpacity={active ? 0.35 + (i / RINGS) * 0.65 : 0.45}
              initial={reduce ? false : { pathLength: 0, opacity: 0 }}
              animate={{ pathLength: 1, opacity: 1 }}
              transition={{ duration: 0.9, delay: 0.08 * i, ease: [0.22, 1, 0.36, 1] }}
            />
          );
        })}
      </svg>
      <figcaption className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-display text-6xl font-bold leading-none tabular-nums" style={{ color }}>
          {score}
        </span>
        <span className="mt-1 text-sm text-ink-muted">100 üzerinden</span>
        <span className="mt-2 rounded-full px-2.5 py-0.5 text-xs font-semibold" style={{ color, background: `color-mix(in srgb, ${color} 14%, transparent)` }}>
          {label} risk
        </span>
      </figcaption>
    </figure>
  );
}
