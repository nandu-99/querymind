import { BrandMark } from "../layout/Brand"

export function PageLoader({ label, className = "" }: { label: string; className?: string }) {
  return (
    <div role="status" className={`grid place-items-center ${className}`}>
      <span className="sr-only">{label}</span>
      <span aria-hidden="true" className="relative grid size-14 place-items-center rounded-full bg-accent-soft/70 text-accent">
        <span className="absolute inset-0 rounded-full border-2 border-accent/15 border-t-accent motion-safe:animate-spin" />
        <BrandMark className="size-7" />
      </span>
    </div>
  )
}

export function ChatProgress({ label, compact = false }: { label: string; compact?: boolean }) {
  return (
    <div role="status" className={`flex min-h-7 items-center gap-2.5 text-muted ${compact ? "text-[10px]" : "text-sm"}`}>
      <span aria-hidden="true" className="inline-flex shrink-0 items-center gap-1 rounded-full bg-accent-soft p-2">
        <span className="sample-dot size-1.5 rounded-full bg-accent" />
        <span className="sample-dot size-1.5 rounded-full bg-accent [animation-delay:120ms]" />
        <span className="sample-dot size-1.5 rounded-full bg-accent [animation-delay:240ms]" />
      </span>
      <span>{label}</span>
    </div>
  )
}
