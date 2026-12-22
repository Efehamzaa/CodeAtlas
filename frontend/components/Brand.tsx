import Link from "next/link";

export function Brand() {
  return (
    <Link href="/" className="group inline-flex items-center gap-2.5" aria-label="CodeAtlas ana sayfa">
      <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden>
        <circle cx="14" cy="14" r="12.5" fill="none" stroke="var(--color-line-strong)" />
        <circle cx="14.6" cy="13.4" r="8" fill="none" stroke="var(--color-ink-faint)" />
        <circle cx="15.2" cy="12.8" r="3.6" fill="none" stroke="var(--color-shoal)" strokeWidth="1.5" />
        <circle cx="15.2" cy="12.8" r="1.2" fill="var(--color-shoal)" />
      </svg>
      <span className="font-display text-lg font-semibold tracking-tight">CodeAtlas</span>
    </Link>
  );
}
