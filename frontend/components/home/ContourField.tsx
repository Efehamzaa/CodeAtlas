import { ringPath } from "@/lib/contour";

/** Ana sayfadaki dekoratif topografya: iki tepe etrafında eş yükselti çizgileri. */
export function ContourField({ className = "" }: { className?: string }) {
  const peaks = [
    { x: 520, y: 260, rings: 14, step: 26, seed: 1.3 },
    { x: 860, y: 520, rings: 9, step: 24, seed: 4.1 },
  ];
  return (
    <svg viewBox="0 0 1100 760" className={className} aria-hidden preserveAspectRatio="xMidYMid slice">
      {peaks.map((p) =>
        Array.from({ length: p.rings }, (_, i) => {
          const r = 14 + (p.rings - i) * p.step;
          const major = (p.rings - i) % 5 === 0;
          return (
            <path
              key={`${p.x}-${i}`}
              d={ringPath(p.x + i * 2.2, p.y - i * 1.6, r, p.seed + i * 0.21, 0.09)}
              fill="none"
              stroke="var(--color-line-strong)"
              strokeOpacity={major ? 0.55 : 0.28}
              strokeWidth={major ? 1.3 : 0.9}
            />
          );
        }),
      )}
      <circle cx={532} cy={248} r={3.5} fill="var(--color-shoal)" />
      <circle cx={532} cy={248} r={10} fill="none" stroke="var(--color-shoal)" strokeOpacity={0.5} />
    </svg>
  );
}
