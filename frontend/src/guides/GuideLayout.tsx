import * as Collapsible from "@radix-ui/react-collapsible"
import { IconArrowRight, IconBook2, IconChevronDown } from "@tabler/icons-react"
import { useEffect, useLayoutEffect, useState, type ReactNode } from "react"
import { Link, NavLink, useLocation } from "react-router-dom"
import { guideLinks, PublicHeader, secondaryAction } from "../layout/PublicHeader"

export type GuideSectionLink = { id: string; label: string }
const tryButton = "brand-action inline-flex min-h-11 items-center justify-center gap-2 rounded-[10px] px-4 py-2.5 text-sm font-semibold whitespace-nowrap"

function GuideContents({ sections, activeId, onSectionClick }: {
  sections: GuideSectionLink[]
  activeId: string
  onSectionClick: (id: string) => void
}) {
  return (
    <>
      <div className="px-2.5">
        <p className="mb-2 text-xs font-semibold text-subtle">Guides</p>
        <nav aria-label="QueryMind guides" className="space-y-0.5">
          {guideLinks.map(({ label, href }) => (
            <NavLink key={href} to={href} className="block rounded-lg px-3 py-2 text-sm text-muted hover:bg-panel hover:text-ink aria-[current=page]:bg-accent-soft aria-[current=page]:font-semibold aria-[current=page]:text-accent">
              {label}
            </NavLink>
          ))}
        </nav>
      </div>
      <div className="mt-5 border-t border-edge px-2.5 pt-4">
        <p className="mb-2 text-xs font-semibold text-subtle">On this page</p>
        <nav aria-label="On this page" className="space-y-0.5">
          {sections.map(({ id, label }) => (
            <a key={id} href={`#${id}`} onClick={() => onSectionClick(id)} aria-current={activeId === id ? "location" : undefined}
              className="block rounded-lg px-3 py-1.5 text-[13px] leading-relaxed text-muted hover:bg-panel hover:text-ink aria-[current=location]:bg-accent-soft/60 aria-[current=location]:font-medium aria-[current=location]:text-accent">
              {label}
            </a>
          ))}
        </nav>
      </div>
    </>
  )
}

function GuideSidebar({ sections }: { sections: GuideSectionLink[] }) {
  const [open, setOpen] = useState(false)
  const [activeId, setActiveId] = useState(() => window.location.hash.slice(1) || sections[0].id)

  useEffect(() => {
    const observer = new IntersectionObserver((entries) => {
      const visible = entries.filter((entry) => entry.isIntersecting)
        .sort((left, right) => left.boundingClientRect.top - right.boundingClientRect.top)
      if (visible.length) setActiveId(visible[0].target.id)
    }, { rootMargin: "-95px 0px -55% 0px" })
    for (const { id } of sections) {
      const section = document.getElementById(id)
      if (section) observer.observe(section)
    }
    return () => observer.disconnect()
  }, [sections])

  return (
    <aside className="min-w-0 self-start lg:sticky lg:top-24">
      <div className="hidden max-h-[calc(100dvh-7.5rem)] overflow-auto rounded-2xl border border-edge bg-white/75 px-2 py-4 lg:block">
        <GuideContents sections={sections} activeId={activeId} onSectionClick={setActiveId} />
      </div>
      <Collapsible.Root open={open} onOpenChange={setOpen} className="rounded-xl border border-edge bg-white/75 lg:hidden">
        <Collapsible.Trigger className="group flex min-h-11 w-full items-center gap-2 rounded-xl px-3.5 py-2.5 text-sm font-medium">
          <IconBook2 size={16} className="text-accent" aria-hidden="true" /> Guide contents
          <IconChevronDown size={16} className="ml-auto text-subtle group-data-[state=open]:rotate-180" aria-hidden="true" />
        </Collapsible.Trigger>
        <Collapsible.Content className="border-t border-edge px-2 py-3">
          <GuideContents sections={sections} activeId={activeId} onSectionClick={(id) => {
            setActiveId(id)
            setOpen(false)
            requestAnimationFrame(() => document.getElementById(id)?.scrollIntoView({ block: "start" }))
          }} />
        </Collapsible.Content>
      </Collapsible.Root>
    </aside>
  )
}

export function GuideLayout({ title, description, sections, question, next, children }: {
  title: string
  description: string
  sections: GuideSectionLink[]
  question: string
  next: { href: string; label: string }
  children: ReactNode
}) {
  const { pathname, hash } = useLocation()
  const tryLocation = { pathname: "/chat", search: new URLSearchParams({ q: question }).toString() }

  useLayoutEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView({ block: "start" })
    else window.scrollTo(0, 0)
  }, [pathname, hash])

  useEffect(() => {
    const previousTitle = document.title
    document.title = `${title} | QueryMind`
    return () => { document.title = previousTitle }
  }, [title])

  return (
    <div id="top" className="relative min-h-dvh bg-linear-to-b from-[#f0f0ee] via-paper to-[#f2f0ed]">
      <PublicHeader />
      <main className="landing-shell grid gap-5 pt-5 pb-16 sm:gap-7 sm:pt-8 sm:pb-24 lg:grid-cols-[215px_minmax(0,1fr)] lg:gap-9 xl:gap-11">
        <GuideSidebar key={pathname} sections={sections} />
        <article className="min-w-0">
          <header className="landing-enter relative isolate overflow-hidden rounded-2xl border border-white/90 bg-panel px-5 py-8 shadow-[0_12px_34px_#3326450a] [--enter-offset:8px] sm:rounded-3xl sm:px-8 sm:py-10 lg:px-10 lg:py-12">
            <div aria-hidden="true" className="workspace-data-light pointer-events-none absolute inset-0 -z-10" />
            <h1 className="max-w-[17ch] text-[clamp(39px,5vw,68px)] leading-[1.04] font-[490] tracking-[-.061em]">{title}</h1>
            <p className="mt-4 max-w-[56ch] text-base leading-relaxed text-muted sm:text-lg">{description}</p>
            <Link to={tryLocation} className={`${tryButton} mt-6`}>Try this in chat <IconArrowRight size={17} aria-hidden="true" /></Link>
          </header>
          <div className="mt-9 space-y-10 sm:mt-12 sm:space-y-13">{children}</div>
          <nav aria-label="Continue exploring" className="mt-10 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-edge bg-white/80 px-4 py-4 sm:mt-12 sm:px-6">
            <Link to={tryLocation} className={tryButton}>Try this in chat</Link>
            <Link to={next.href} className={secondaryAction}>{next.label}</Link>
          </nav>
        </article>
      </main>
      <footer className="border-t border-edge">
        <div className="landing-shell flex flex-wrap items-center justify-between gap-3 py-5 text-sm text-muted">
          <Link to="/" className="rounded-sm hover:text-accent">QueryMind</Link>
          <a href="#top" className="rounded-sm hover:text-accent">Back to top</a>
        </div>
      </footer>
    </div>
  )
}

export function GuideSection({ id, title, summary, children }: {
  id: string
  title: string
  summary?: string
  children: ReactNode
}) {
  return (
    <section id={id} aria-labelledby={`${id}-heading`} className="scroll-mt-24 border-b border-edge pb-8 sm:pb-10">
      <h2 id={`${id}-heading`} className="text-[clamp(26px,3vw,36px)] leading-[1.12] font-[550] tracking-[-.046em]">{title}</h2>
      {summary && <p className="mt-3 max-w-[66ch] text-base leading-relaxed text-muted">{summary}</p>}
      <div className="mt-5">{children}</div>
    </section>
  )
}
