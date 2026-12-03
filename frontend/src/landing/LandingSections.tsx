import {
  IconBook2, IconChartBar, IconCheck, IconChevronUp, IconCircle, IconCode, IconDatabase, IconHelpCircle,
  IconLoader2, IconMessage, IconPlayerPlay, IconRotateClockwise, IconSearch, IconShieldCheck,
} from "@tabler/icons-react"
import { useEffect, useRef, useState, type ComponentType, type ReactNode } from "react"
import { Link } from "react-router-dom"
import { BrandMark } from "../layout/Brand"

export const secondaryAction = "inline-flex min-h-11 items-center justify-center gap-2 rounded-[10px] border border-white bg-[#fcfbf8dc] px-4 py-2.5 text-sm font-semibold whitespace-nowrap shadow-[0_1px_2px_#3e2a221d,0_5px_14px_#3e2a220e] hover:bg-white"
const heading = "text-[clamp(34px,4.15vw,60px)] leading-[1.06] font-[480] tracking-[-.057em]"
const workflowSteps = [
  { label: "Find the right tables", icon: IconSearch },
  { label: "Write the SQL query", icon: IconCode },
  { label: "Check that it only reads data", icon: IconShieldCheck },
  { label: "Run it and explain the result", icon: IconChartBar },
]
const workflowPaths = [
  "M 300 109 H 327 Q 345 109 345 127 V 219 Q 345 237 363 237 H 385",
  "M 300 237 H 385",
  "M 300 365 H 327 Q 345 365 345 347 V 255 Q 345 237 363 237 H 385",
  "M 615 237 H 637 Q 655 237 655 219 V 151 Q 655 133 673 133 H 700",
  "M 615 237 H 637 Q 655 237 655 255 V 323 Q 655 341 673 341 H 700",
]

function WorkflowCard({ icon: Icon, title, children }: {
  icon: ComponentType<{ size?: number }>
  title: string
  children: ReactNode
}) {
  return (
    <div className="relative rounded-xl border border-white/90 bg-paper p-4 pt-5 text-ink shadow-[0_3px_8px_#2920180b] sm:p-5 sm:pt-6">
      <span aria-hidden="true" className="absolute -top-3.5 left-3.5 grid size-7 place-items-center rounded-lg border-2 border-[#f0edea] bg-paper text-accent"><Icon size={15} /></span>
      <h3 className="mb-3 text-sm leading-tight font-semibold tracking-tight sm:text-base">{title}</h3>
      {children}
    </div>
  )
}

export function LandingWorkflow() {
  const panel = useRef<HTMLDivElement>(null)
  const [inView, setInView] = useState(false)
  const [reduceMotion, setReduceMotion] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches)
  const [completed, setCompleted] = useState(0)
  const count = workflowSteps.length
  const done = reduceMotion ? count : completed
  const active = inView && done < count

  useEffect(() => {
    const preference = window.matchMedia("(prefers-reduced-motion: reduce)")
    const update = () => setReduceMotion(preference.matches)
    preference.addEventListener("change", update)
    const observer = new IntersectionObserver(([entry]) => setInView(entry.intersectionRatio >= 0.3), {
      threshold: 0.3, rootMargin: "-74px 0px 0px 0px",
    })
    if (panel.current) observer.observe(panel.current)
    return () => {
      observer.disconnect()
      preference.removeEventListener("change", update)
    }
  }, [])

  useEffect(() => {
    if (!active) return
    const timer = window.setTimeout(() => setCompleted((value) => Math.min(value + 1, count)), done === 0 ? 480 : 340)
    return () => window.clearTimeout(timer)
  }, [active, count, done])

  function replay() {
    setCompleted(0)
    if (!inView) panel.current?.scrollIntoView({ block: "center" })
  }

  return (
    <section id="how-it-works" aria-labelledby="query-workflow-title" className="landing-shell scroll-mt-24 pt-8 pb-20 sm:pt-12 sm:pb-28">
      <div className="mb-9 flex flex-wrap items-end justify-between gap-x-6 gap-y-4 sm:mb-11">
        <h2 id="query-workflow-title" className={`max-w-[880px] ${heading}`}>From a question to an answer.</h2>
        <button type="button" disabled={active} onClick={replay} className="inline-flex min-h-9 items-center gap-2 rounded-[9px] border border-white/85 bg-white/45 px-3 py-1.5 text-sm font-semibold shadow-sm hover:bg-white disabled:opacity-70 motion-reduce:hidden">
          <IconRotateClockwise size={16} aria-hidden="true" /> Replay example
        </button>
      </div>
      <div className="relative isolate overflow-hidden rounded-2xl border border-white/70 bg-[#efedeb] px-4 py-8 sm:rounded-[24px] sm:px-7 sm:py-9 lg:px-[4.6%] lg:py-11">
        <div className="workflow-light pointer-events-none absolute inset-0 -z-10" aria-hidden="true" />
        <svg viewBox="0 0 1000 474" preserveAspectRatio="none" className="pointer-events-none absolute inset-0 hidden size-full lg:block" aria-hidden="true">
          {workflowPaths.map((path, index) => (
            <path key={path} d={path} fill="none" stroke={(index === 3 && done === count) || (index === 4 && done >= 3) ? "#886bb9" : "#d4cbd8"} strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
          ))}
          {active && workflowPaths.slice(0, 3).map((path, index) => (
            <path key={path} d={path} fill="none" stroke="#a384ce" strokeWidth="1.5" vectorEffect="non-scaling-stroke"
              pathLength={100} className="workflow-pulse" style={{ animationDelay: `${index * 170}ms` }} />
          ))}
        </svg>
        <div className="relative grid items-center gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,.92fr)_minmax(0,1fr)] lg:gap-[8.6%]">
          <div className="grid gap-6 sm:grid-cols-3 lg:grid-cols-1">
            <WorkflowCard icon={IconMessage} title="Ask a question"><p className="text-sm leading-snug text-muted">How much did customers pay for orders with electronics in each delivery city?</p></WorkflowCard>
            <WorkflowCard icon={IconDatabase} title="Find the right data"><p className="text-sm leading-snug text-muted">Look up orders, delivery addresses, and payments in the sample marketplace.</p></WorkflowCard>
            <WorkflowCard icon={IconBook2} title="Check what the numbers mean"><p className="text-sm leading-snug text-muted">Count successful payments once, even if an order has several electronics items.</p></WorkflowCard>
          </div>
          <div ref={panel} id="query-steps" className="scroll-mt-24 rounded-2xl border border-white bg-paper p-4 shadow-[0_18px_38px_#33264524] sm:p-5">
            <h3 className="text-base font-semibold tracking-tight">What QueryMind does</h3>
            <ol className="mt-3">
              {workflowSteps.map(({ label, icon: Icon }, index) => {
                const finished = index < done
                const running = active && index === done
                return (
                  <li key={label} className="flex min-h-11 items-center gap-2 border-b border-edge py-2 text-xs leading-snug last:border-0">
                    <Icon size={16} className="shrink-0 text-accent" aria-hidden="true" />
                    <span className="flex-1">{label}</span>
                    {finished ? <IconCheck size={15} className="text-success" aria-hidden="true" />
                      : running ? <IconLoader2 size={15} className="text-accent motion-safe:animate-spin" aria-hidden="true" />
                        : <IconCircle size={13} className="text-subtle/60" aria-hidden="true" />}
                    <span className="sr-only">{finished ? "Done" : running ? "In progress" : "Waiting"}</span>
                  </li>
                )
              })}
            </ol>
            <div className="mt-3 h-1 overflow-hidden rounded-full bg-edge" aria-hidden="true">
              <div className="h-full origin-left rounded-full bg-accent motion-safe:transition-transform" style={{ transform: `scaleX(${done / count})` }} />
            </div>
            <p role="status" className="mt-2.5 text-xs text-subtle">{done} of {count} steps done</p>
          </div>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-1">
            <WorkflowCard icon={IconChartBar} title="Get a clear answer">
              <div className="min-h-[94px]">
                {done === count ? (
                  <ul className="divide-y divide-edge text-xs">
                    {[["Bengaluru", "₹9,098"], ["Hyderabad", "₹6,497"], ["Pune", "₹4,399"]].map(([city, value]) => (
                      <li key={city} className="flex justify-between gap-2 py-1.5"><span>{city}</span><strong>{value}</strong></li>
                    ))}
                  </ul>
                ) : <p className="text-sm leading-snug text-muted">The answer appears after the query runs.</p>}
              </div>
            </WorkflowCard>
            <WorkflowCard icon={IconCode} title="See the SQL">
              <p className="text-sm leading-snug text-muted">{done >= 3 ? "The read-only query passed its checks. You can see the query in the sample." : "QueryMind checks the SQL before it runs."}</p>
              <a href="#sample-question" className="mt-2 inline-block rounded-sm text-xs font-semibold text-accent underline-offset-4 hover:underline">Open sample</a>
            </WorkflowCard>
          </div>
        </div>
      </div>
    </section>
  )
}

const features = [
  {
    id: "follow-up", icon: IconChartBar, title: "Ask a follow-up", preview: "Follow-up question",
    description: "Ask for a chart after you get an answer. QueryMind uses the numbers from that answer.",
    content: <div className="space-y-3">
      <p className="ml-auto max-w-fit rounded-lg bg-accent-soft px-3 py-2 text-sm">Show that as a bar chart.</p>
      <div className="flex items-center gap-2 rounded-lg border border-edge p-3 text-sm text-muted"><IconChartBar size={17} className="text-accent" aria-hidden="true" /> Chart from the last answer</div>
    </div>,
  },
  {
    id: "browse-tables", icon: IconDatabase, title: "Look at the data", preview: "Data preview",
    description: "Browse tables, see how they connect, and filter rows to check a result.",
    content: <ul className="divide-y divide-edge text-sm">
      <li className="flex justify-between gap-2 py-2"><span>Orders</span><span className="text-subtle">Order status</span></li>
      <li className="flex justify-between gap-2 py-2"><span>Addresses</span><span className="text-subtle">Delivery city</span></li>
      <li className="flex justify-between gap-2 py-2"><span>Payments</span><span className="text-subtle">Amount paid</span></li>
    </ul>,
  },
  {
    id: "business-definitions", icon: IconBook2, title: "Use the same definitions", preview: "Business definitions",
    description: "Save what a business term means so QueryMind can use it when it answers.",
    content: <div className="rounded-lg border border-edge bg-panel p-3">
      <p className="text-sm font-semibold">Captured payments</p>
      <p className="mt-1.5 text-[13px] leading-relaxed text-muted">Money successfully collected from customers before refunds.</p>
    </div>,
  },
]

export function LandingFeatures() {
  return (
    <section id="explore-data" aria-labelledby="query-features-title" className="landing-shell scroll-mt-24 pb-20 sm:pb-28">
      <h2 id="query-features-title" className={`max-w-[740px] ${heading}`}>Go deeper when you need to.</h2>
      <p className="mt-4 max-w-[615px] text-base leading-relaxed text-muted sm:text-lg">Keep asking questions, check the data behind an answer, and see what each number means.</p>
      <div className="mt-9 grid gap-x-7 gap-y-10 md:grid-cols-3 lg:mt-12">
        {features.map(({ id, icon: Icon, title, description, preview, content }) => (
          <article key={id} id={id} className="scroll-mt-24">
            <div className="collaboration-panel rounded-2xl border border-white/85 p-3.5 pb-0 lg:p-5 lg:pb-0">
              <div className="min-h-[182px] rounded-t-xl border border-edge bg-paper shadow-[0_-5px_16px_#34212a0c]">
                <div className="flex min-h-11 items-center gap-2 border-b border-edge px-4 text-[13px] font-semibold"><Icon size={16} className="shrink-0 text-accent" aria-hidden="true" /> {preview}</div>
                <div className="p-4">{content}</div>
              </div>
            </div>
            <h3 className="mt-4 text-xl leading-tight font-semibold tracking-[-.035em] sm:mt-5">{title}</h3>
            <p className="mt-2 max-w-[36ch] text-[15px] leading-relaxed text-muted">{description}</p>
          </article>
        ))}
      </div>
    </section>
  )
}

const safeguards = [
  { id: "read-only", icon: IconDatabase, title: "Read-only database access", description: "The database account used for answers can read marketplace data. It cannot change it." },
  { id: "query-checks", icon: IconShieldCheck, title: "Check SQL before it runs", description: "QueryMind checks the query and runs it only if it meets the rules for reading data." },
  { id: "clarification", icon: IconHelpCircle, title: "Ask when a question is unclear", description: "If “best city” could mean several things, QueryMind asks what you want to compare." },
  { id: "show-the-work", icon: IconCode, title: "Show the work", description: "See the SQL, the tables used, and the definition behind the number." },
]

export function LandingSafeguards() {
  return (
    <section id="system-design" aria-labelledby="security-title" className="landing-shell scroll-mt-24">
      <div id="security" className="relative isolate scroll-mt-24 overflow-hidden rounded-3xl bg-[#242529] px-6 py-10 text-[#f7f6f4] shadow-[inset_0_1px_0_#ffffff27] sm:px-10 sm:py-14 lg:px-[5%] lg:py-16">
        <div aria-hidden="true" className="security-grid pointer-events-none absolute inset-0 -z-10" />
        <div aria-hidden="true" className="security-rings pointer-events-none absolute -top-[178px] -right-[130px] -z-10 size-[470px] rounded-full sm:-top-[224px] sm:-right-[96px] sm:size-[560px]" />
        <h2 id="security-title" className="max-w-[700px] text-[clamp(34px,4.15vw,60px)] leading-[1.06] font-[480] tracking-[-.052em]">See how each answer was made.</h2>
        <p className="mt-4 max-w-[590px] text-base leading-relaxed text-[#ded9df] sm:text-lg">QueryMind checks SQL before it runs and shows how it worked out the answer.</p>
        <ul className="mt-9 grid gap-x-6 gap-y-8 sm:mt-11 sm:grid-cols-2 lg:grid-cols-4">
          {safeguards.map(({ id, icon: Icon, title, description }) => (
            <li id={id} key={id} className="scroll-mt-24">
              <span className="grid size-10 place-items-center rounded-xl border border-white/20 bg-white/8 text-white"><Icon size={19} aria-hidden="true" /></span>
              <h3 className="mt-3 text-base font-semibold tracking-tight">{title}</h3>
              <p className="mt-2 max-w-[30ch] text-sm leading-relaxed text-[#d2cdd4]">{description}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}

export function LandingClosing() {
  return (
    <section id="try-querymind" aria-labelledby="closing-title" className="relative isolate mt-7 scroll-mt-24 py-18 text-center sm:mt-10 sm:py-26">
      <div aria-hidden="true" className="closing-light pointer-events-none absolute inset-0 -z-10" />
      <div className="landing-shell">
        <h2 id="closing-title" className="mx-auto max-w-[920px] text-[clamp(36px,4.85vw,70px)] leading-[1.04] font-[490] tracking-[-.061em]">Start with a sample question.</h2>
        <p className="mx-auto mt-4 max-w-[490px] text-base leading-relaxed text-muted sm:text-lg">Explore a fictional Indian marketplace with sample orders and payments from Bengaluru, Hyderabad, and Pune.</p>
        <div className="mt-7 flex flex-wrap justify-center gap-2 sm:gap-3">
          <a href="#sample-question" className="brand-action inline-flex min-h-11 items-center gap-2 rounded-[10px] px-4 text-sm font-semibold"><IconPlayerPlay size={16} aria-hidden="true" /> Try a question</a>
          <a href="#how-it-works" className={secondaryAction}>See how it works</a>
        </div>
      </div>
    </section>
  )
}

const footerGroups = [
  { title: "Demo", accent: "from-[#8796c4] to-[#efab64]", links: [["Try a question", "#sample-question"], ["See the calculation", "#sample-calculation"]] },
  { title: "Guides", accent: "from-[#f4b769] to-[#ea826d]", links: [["How it works", "#how-it-works"], ["System design", "#system-design"], ["Query steps", "#query-steps"]] },
  { title: "Explore data", accent: "from-[#e88a71] to-[#9c82bb]", links: [["Follow-up questions", "#follow-up"], ["Browse tables", "#browse-tables"], ["Business definitions", "#business-definitions"]] },
  { title: "Checks", accent: "from-[#af84ac] to-[#788ac6]", links: [["Read-only access", "#read-only"], ["SQL checks", "#query-checks"]] },
  { title: "QueryMind", accent: "from-[#7f94c4] to-[#eaaf75]", links: [["Open workspace", "/chat"], ["About the sample", "#try-querymind"], ["Back to top", "#top"]] },
]
const footerLink = "inline-flex items-center gap-1 rounded-sm text-sm text-muted underline-offset-4 hover:text-ink hover:underline"

export function LandingFooter() {
  return (
    <footer className="relative isolate overflow-hidden bg-[#f0f0ee]">
      <nav aria-label="Footer" className="landing-shell grid grid-cols-2 gap-x-5 gap-y-4 pt-5 min-[520px]:grid-cols-3 sm:px-5 sm:pt-7 lg:grid-cols-5 lg:gap-x-9 lg:px-10">
        {footerGroups.map(({ title, accent, links }) => (
          <div key={title}>
            <h2 className="text-sm font-semibold sm:text-base">{title}</h2>
            <div className={`mt-2.5 h-0.5 w-12 rounded-full bg-linear-to-r sm:w-16 ${accent}`} aria-hidden="true" />
            <ul className="mt-3 space-y-2">
              {links.map(([label, href]) => (
                <li key={href}>
                  {href.startsWith("/") ? <Link to={href} className={footerLink}>{label}</Link>
                    : <a href={href} className={footerLink}>{label}{href === "#top" && <IconChevronUp size={14} aria-hidden="true" />}</a>}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      <div aria-hidden="true" className="footer-wordmark landing-shell pointer-events-none flex items-center justify-center gap-[.18em] pt-7 pb-2 text-[clamp(41px,13vw,184px)] leading-[.88] select-none sm:pt-8 sm:pb-3 lg:pt-10 lg:pb-4">
        <span className="footer-mark inline-flex"><BrandMark className="size-[.65em]" /></span>
        <span className="pb-[.09em] font-[490] tracking-[-.096em]">QueryMind<span className="ml-[.03em]">.</span></span>
      </div>
      <div aria-hidden="true" className="footer-spectrum relative h-11 overflow-hidden sm:h-16 lg:h-[88px]">
        <div className="optics-facets absolute inset-y-0 left-0 w-[calc(100%+60px)] origin-top-left -skew-x-[16deg]" />
      </div>
    </footer>
  )
}
