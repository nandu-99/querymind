import { IconMessage, IconTable } from "@tabler/icons-react"
import { Link } from "react-router-dom"
import chartImage from "../assets/guides/return-chart.png"
import resultImage from "../assets/guides/return-rate.png"
import traceImage from "../assets/guides/return-trace.png"
import { breakdownPrompt, chartPrompt, returnsPrompt } from "../chat/walkthrough"
import { GuideLayout, GuideSection } from "./GuideLayout"

const sections = [
  { id: "ask-a-question", label: "Find the city with the highest return rate" },
  { id: "follow-up", label: "Break down returns by category" },
  { id: "check-the-numbers", label: "Verify the answer" },
  { id: "make-a-chart", label: "Chart the breakdown" },
]

function Question({ text }: { text: string }) {
  return (
    <blockquote className="flex max-w-[760px] gap-3 rounded-2xl border border-edge bg-white px-4 py-4 sm:px-5">
      <IconMessage size={19} className="mt-0.5 shrink-0 text-accent" aria-hidden="true" />
      <p className="text-base leading-relaxed font-medium">{text}</p>
    </blockquote>
  )
}

function Screenshot({ src, alt, caption, width, height }: {
  src: string
  alt: string
  caption: string
  width: number
  height: number
}) {
  return (
    <figure className="mt-4 max-w-[760px] overflow-hidden rounded-2xl border border-edge bg-white shadow-[0_5px_18px_#33264509]">
      <img src={src} alt={alt} width={width} height={height} loading="lazy" decoding="async" className="mx-auto h-auto max-w-full" />
      <figcaption className="border-t border-edge px-3.5 py-2.5 text-xs leading-relaxed text-muted">{caption}</figcaption>
    </figure>
  )
}

export default function HowItWorksPage() {
  return (
    <GuideLayout
      title="How it works"
      description="Use QueryMind to investigate returns in a sample online marketplace. Find the city with the highest return rate, see which products were returned, and verify the numbers before you chart them."
      sections={sections}
      question={returnsPrompt}
      next={{ href: "/system-design", label: "See the system design" }}
    >
      <GuideSection id="ask-a-question" title={sections[0].label}
        summary="Type this question into chat. QueryMind shows the SQL, displays its progress, and returns the answer.">
        <Question text={returnsPrompt} />
        <p className="mt-4 max-w-[66ch] text-sm leading-relaxed text-muted">
          <strong className="text-ink">Guwahati had the highest return rate at 14.40%.</strong> The rate is the share of delivered orders placed in March 2026 that had at least one return marked as received.
        </p>
        <Screenshot src={resultImage} width={760} height={324}
          alt="QueryMind shows Guwahati with an order return rate of 14.40%."
          caption="The top-ranked city in the sample data." />
      </GuideSection>

      <GuideSection id="follow-up" title={sections[1].label}
        summary="Ask this in the same chat. QueryMind uses Guwahati and the March order dates from the previous answer.">
        <Question text={breakdownPrompt} />
        <p className="mt-4 max-w-[66ch] text-sm leading-relaxed text-muted">
          <strong className="text-ink">Apparel led with 6 returned units.</strong> This time, the result counts individual items returned. The city ranking counted orders that had a return.
        </p>
      </GuideSection>

      <GuideSection id="check-the-numbers" title={sections[2].label}
        summary="Under the category breakdown, open “How this was calculated” to see which dates, city, and source tables QueryMind used. Open “Executed SQL” to read or copy the exact query.">
        <Screenshot src={traceImage} width={718} height={755}
          alt="The calculation panel shows a March 2026 order filter, Guwahati, received returns, and a link to return items."
          caption="The calculation shows Guwahati, March order dates, and returns marked as received." />
        <Link to="/data/preview?table=return_items" className="mt-4 inline-flex items-center gap-2 rounded-md text-sm font-semibold text-accent hover:underline">
          <IconTable size={17} aria-hidden="true" /> Browse the return items table
        </Link>
      </GuideSection>

      <GuideSection id="make-a-chart" title={sections[3].label}
        summary="Ask for a chart in the same chat. QueryMind uses the rows from the category breakdown to draw the bars.">
        <Question text={chartPrompt} />
        <Screenshot src={chartImage} width={760} height={553}
          alt="A horizontal bar chart shows Apparel leading with six returned units, followed by Beauty and Electronics with five each."
          caption="Apparel had 6 returned units. Beauty and Electronics each had 5." />
      </GuideSection>
    </GuideLayout>
  )
}
