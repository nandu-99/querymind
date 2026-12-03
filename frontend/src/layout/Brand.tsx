import { Link } from "react-router-dom"

export function BrandMark({ className = "size-5" }: { className?: string }) {
  return <span aria-hidden="true" className={`inline-block shrink-0 bg-current [mask:url(/querymind-mark.svg)_center/contain_no-repeat] ${className}`} />
}

export function Brand() {
  return (
    <Link to="/" aria-label="QueryMind home" className="inline-flex w-fit items-center gap-2.5 rounded-lg text-[23px] font-semibold tracking-[-.075em]">
      <span className="grid size-8 shrink-0 place-items-center rounded-[9px] bg-ink text-white"><BrandMark /></span>
      <span>QueryMind<span className="text-accent" aria-hidden="true">.</span></span>
    </Link>
  )
}
