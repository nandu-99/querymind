import { Link, NavLink } from "react-router-dom"
import { Brand } from "./Brand"

export const guideLinks = [
  { label: "How it works", href: "/how-it-works" },
  { label: "System design", href: "/system-design" },
]

export const secondaryAction = "inline-flex min-h-11 items-center justify-center gap-2 rounded-[10px] border border-white bg-[#fcfbf8dc] px-4 py-2.5 text-sm font-semibold whitespace-nowrap shadow-[0_1px_2px_#3e2a221d,0_5px_14px_#3e2a220e] hover:bg-white"

const headerLink = "hidden rounded-sm text-sm font-medium text-muted hover:text-ink aria-[current=page]:text-accent sm:inline"

export function PublicHeader({ landing = false }: { landing?: boolean }) {
  return (
    <header className="sticky top-0 z-30 bg-[#f2f1eedb] backdrop-blur-md">
      <div className="landing-shell flex min-h-16 items-center justify-between gap-3 sm:min-h-[72px]">
        <Brand />
        <nav aria-label="Main navigation" className="flex items-center gap-3 sm:gap-7">
          {guideLinks.map(({ label, href }) => (
            <NavLink key={href} to={href} className={headerLink}>{label}</NavLink>
          ))}
          {landing && <a href="#explore-data" className={headerLink}>Explore data</a>}
          <Link to="/chat" className="inline-flex min-h-9 items-center rounded-[9px] border border-white/85 bg-white/50 px-3 py-1.5 text-sm font-semibold whitespace-nowrap shadow-sm hover:bg-white">Open workspace</Link>
        </nav>
      </div>
    </header>
  )
}
