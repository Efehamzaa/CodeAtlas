/** Kontur (eş yükselti) çizgisi üretimi: deterministik, hafif dalgalı kapalı eğriler. */

function wobble(angle: number, seed: number, amount: number): number {
  return (
    Math.sin(angle * 3 + seed * 1.7) * 0.5 +
    Math.sin(angle * 5 + seed * 2.9) * 0.3 +
    Math.sin(angle * 2 - seed * 0.7) * 0.2
  ) * amount;
}

export function ringPath(cx: number, cy: number, r: number, seed: number, amount = 0.06, points = 72): string {
  const pts: [number, number][] = [];
  for (let i = 0; i < points; i++) {
    const a = (i / points) * Math.PI * 2;
    const rr = r * (1 + wobble(a, seed, amount));
    pts.push([cx + Math.cos(a) * rr, cy + Math.sin(a) * rr]);
  }
  // Catmull-Rom → kübik Bezier ile yumuşak kapalı eğri
  let d = `M${pts[0][0].toFixed(2)},${pts[0][1].toFixed(2)}`;
  for (let i = 0; i < points; i++) {
    const p0 = pts[(i - 1 + points) % points];
    const p1 = pts[i];
    const p2 = pts[(i + 1) % points];
    const p3 = pts[(i + 2) % points];
    const c1x = p1[0] + (p2[0] - p0[0]) / 6;
    const c1y = p1[1] + (p2[1] - p0[1]) / 6;
    const c2x = p2[0] - (p3[0] - p1[0]) / 6;
    const c2y = p2[1] - (p3[1] - p1[1]) / 6;
    d += ` C${c1x.toFixed(2)},${c1y.toFixed(2)} ${c2x.toFixed(2)},${c2y.toFixed(2)} ${p2[0].toFixed(2)},${p2[1].toFixed(2)}`;
  }
  return d + "Z";
}

/** Metinden (ör. depo adı) sabit bir tohum üretir; aynı depo hep aynı haritayı alır. */
export function seedFrom(text: string): number {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return ((h >>> 0) % 1000) / 100;
}
