import { IconDatabase, IconPlayerPlay } from "@tabler/icons-react"
import { useLayoutEffect } from "react"
import { Link } from "react-router-dom"
import { Brand } from "../layout/Brand"
import { LandingDemo } from "./LandingDemo"
import { LandingClosing, LandingFeatures, LandingFooter, LandingSafeguards, LandingWorkflow, secondaryAction } from "./LandingSections"

function HeroOptics() {
  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10 overflow-hidden">
      <div className="absolute inset-0 bg-[#f0f0ee] [mask-image:linear-gradient(black_75%,transparent)]" />
      <div className="landing-enter absolute inset-x-0 top-0 h-full max-h-[clamp(920px,74vw,1200px)] overflow-hidden [--enter-delay:160ms] [--enter-duration:1150ms] [mask-image:linear-gradient(black_82%,transparent)]">
        <div className="optics-warm absolute inset-0" />
        <div className="optics-spectrum absolute inset-y-0 left-[23vw] w-[calc(100%+370px)] origin-top-left -skew-x-[18deg] opacity-60 sm:left-0 sm:w-[calc(100%+980px)] sm:-skew-x-[39deg] sm:opacity-100" />
        <div className="optics-facet-fade absolute inset-0">
          <div className="optics-facets absolute inset-y-0 left-0 w-[calc(100%+360px)] origin-top-left -skew-x-[16deg]" />
        </div>
        <div className="optics-grain absolute inset-0 opacity-[.085]" />
      </div>
    </div>
  )
}

export default function LandingPage() {
  useLayoutEffect(() => {
    document.getElementById(window.location.hash.slice(1))?.scrollIntoView({ block: "start" })
  }, [])

  return (
    <div id="top" className="relative isolate min-h-dvh overflow-clip bg-linear-[140deg,#f2f1ee_12%,#f7f5f0_59%,#eeedf3_100%]">
      <header className="sticky top-0 z-30 bg-[#f2f1eedb] backdrop-blur-md">
        <div className="landing-shell flex min-h-16 items-center justify-between gap-3 sm:min-h-[72px]">
          <Brand />
          <nav aria-label="Main navigation" className="flex items-center gap-3 sm:gap-7">
            <a href="#how-it-works" className="hidden rounded-sm text-sm font-medium text-muted hover:text-ink sm:inline">How it works</a>
            <a href="#system-design" className="hidden rounded-sm text-sm font-medium text-muted hover:text-ink sm:inline">System design</a>
            <a href="#explore-data" className="hidden rounded-sm text-sm font-medium text-muted hover:text-ink sm:inline">Explore data</a>
            <Link to="/chat" className="inline-flex min-h-9 items-center rounded-[9px] border border-white/85 bg-white/50 px-3 py-1.5 text-sm font-semibold whitespace-nowrap shadow-sm hover:bg-white">Open workspace</Link>
          </nav>
        </div>
      </header>
      <main>
        <section aria-labelledby="landing-title" className="relative isolate">
          <HeroOptics />
          <div className="landing-shell relative pt-[55px] pb-[64px] sm:pt-[clamp(60px,7.1vw,102px)] sm:pb-[88px]">
            <p className="landing-enter inline-flex items-center gap-2 rounded-[7px] border border-white/95 bg-white/35 px-2.5 py-[5px] text-[13px] font-medium text-muted ring-1 ring-ink/5 [--enter-blur:3px]">
              <IconDatabase size={15} className="text-accent" aria-hidden="true" /> A chat tool for marketplace data
            </p>
            <h1 id="landing-title" className="landing-enter mt-[17px] max-w-[770px] text-[clamp(37px,8.8vw,57px)] leading-[1.05] font-[490] tracking-[-.059em] [--enter-blur:7px] [--enter-delay:85ms] sm:text-[clamp(47px,4.75vw,72px)]">
              Ask questions about<br className="hidden min-[800px]:block" /> your data.
            </h1>
            <p className="landing-enter mt-[17px] max-w-[610px] text-[clamp(16px,1.4vw,20px)] leading-[1.55] tracking-[-.025em] text-muted [--enter-blur:5px] [--enter-delay:165ms] sm:mt-[22px]">
              Ask in plain English. QueryMind turns your question into SQL and shows the answer, the numbers, and how it got them.
            </p>
            <div className="landing-enter mt-[23px] flex flex-wrap gap-2 [--enter-blur:4px] [--enter-delay:225ms] sm:mt-[27px] sm:gap-3">
              <a href="#sample-question" className="brand-action inline-flex min-h-11 items-center gap-2 rounded-[10px] px-4 text-sm font-semibold"><IconPlayerPlay size={16} aria-hidden="true" /> Try the sample</a>
              <a href="#how-it-works" className={secondaryAction}>See how it works</a>
            </div>
            <LandingDemo />
          </div>
        </section>

        <LandingWorkflow />
        <LandingFeatures />
        <LandingSafeguards />
        <LandingClosing />
      </main>
      <LandingFooter />
    </div>
  )
}
