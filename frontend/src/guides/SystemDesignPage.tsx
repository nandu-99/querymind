import {
  IconArrowDown, IconArrowRight, IconBraces, IconCpu, IconDatabase, IconMessage, IconServer, IconShieldCheck,
} from "@tabler/icons-react"
import { Link } from "react-router-dom"
import { GuideLayout, GuideSection } from "./GuideLayout"
import { DataModelDiagrams, ReconnectSequence, SubmitQuestionSequence } from "./SystemDesignDiagrams"

const commerceQuestion = "Using Captured payments, how much did customers pay for whole orders containing Electronics, by delivery city?"
const sections = [
  { id: "architecture", label: "Architecture and job queue" },
  { id: "life-of-a-question", label: "From English to SQL" },
  { id: "data-model", label: "Data model" },
  { id: "database-safeguards", label: "Keeping queries read-only" },
  { id: "chat-and-follow-ups", label: "Streaming and reconnecting" },
  { id: "measuring-quality", label: "Measuring SQL accuracy" },
]
const intake = [
  { icon: IconMessage, title: "React chat", detail: "Sends the question." },
  { icon: IconServer, title: "FastAPI", detail: "Checks the session and accepts the question." },
  { icon: IconDatabase, title: "PostgreSQL job queue", detail: "Stores pending questions and their status." },
  { icon: IconCpu, title: "Background worker", detail: "Processes questions and saves progress." },
]
const processing = [
  { icon: IconBraces, title: "AI model via Groq", detail: "Drafts SQL or asks for clarification." },
  { icon: IconShieldCheck, title: "SQL validation", detail: "Checks allowed operations, tables, and functions." },
  { icon: IconDatabase, title: "Marketplace database", detail: "Runs validated SQL using a read-only role." },
]
const safeguards = [
  { title: "Read-only database access", detail: "The worker runs marketplace queries with a read-only role inside a read-only transaction. A separate role writes chat history." },
  { title: "SQL validation", detail: "A SQL parser checks which operations, tables, and functions the query uses. Business rules catch known mistakes, such as joins that duplicate payment amounts." },
  { title: "Query time and row limits", detail: "PostgreSQL stops statements that exceed five seconds. QueryMind returns up to 100 rows in chat." },
  { title: "One repair attempt", detail: "For errors such as an unknown column, the worker can ask the model to revise the SQL once. The revised query goes through the same checks." },
]
const benchmark = [
  { suite: "Original questions", results: "86 of 108", clarification: "12 of 12" },
  { suite: "New reliability questions", results: "14 of 16", clarification: "4 of 4" },
]

function FlowLane({ title, steps }: { title: string; steps: typeof intake }) {
  return (
    <div>
      <h3 className="text-sm font-semibold">{title}</h3>
      <ol className="mt-3 flex flex-col gap-2 md:flex-row md:gap-1.5">
        {steps.map(({ icon: Icon, title: name, detail }, index) => (
          <li key={name} className="flex min-w-0 flex-1 flex-col gap-2 md:flex-row md:gap-1.5">
            {index > 0 && (
              <span aria-hidden="true" className="flex shrink-0 items-center justify-center text-accent/70">
                <IconArrowDown size={15} className="md:hidden" /><IconArrowRight size={15} className="hidden md:block" />
              </span>
            )}
            <div className="min-w-0 flex-1 rounded-xl border border-edge bg-white px-3 py-3.5 shadow-[0_3px_8px_#33264508]">
              <span className="grid size-8 place-items-center rounded-lg bg-accent-soft text-accent"><Icon size={16} aria-hidden="true" /></span>
              <p className="mt-2 text-[13px] leading-tight font-semibold">{name}</p>
              <p className="mt-1 text-xs leading-relaxed text-muted">{detail}</p>
            </div>
          </li>
        ))}
      </ol>
    </div>
  )
}

function ArchitectureDiagram() {
  return (
    <figure aria-labelledby="architecture-caption" className="relative isolate overflow-hidden rounded-2xl border border-edge bg-[#f4f2ef] p-4 sm:p-5">
      <div aria-hidden="true" className="workspace-data-light pointer-events-none absolute inset-0 -z-10 opacity-70" />
      <FlowLane title="Accept and queue the question" steps={intake} />
      <div className="mt-4 border-t border-edge pt-4">
        <FlowLane title="Generate, validate, and run SQL" steps={processing} />
      </div>
      <figcaption id="architecture-caption" className="mt-4 text-xs leading-relaxed text-muted">
        The worker saves progress and results in the chat database. FastAPI streams those saved updates back to the browser.
      </figcaption>
    </figure>
  )
}

export default function SystemDesignPage() {
  return (
    <GuideLayout
      title="System design"
      description="How QueryMind turns a business question into a read-only SQL query, streams progress to chat, and measures answer accuracy."
      sections={sections}
      question={commerceQuestion}
      next={{ href: "/how-it-works", label: "See the user walkthrough" }}
    >
      <GuideSection id="architecture" title={sections[0].label}
        summary="Generating SQL and querying the database can take several seconds. FastAPI saves the question as a job in PostgreSQL and returns the URL for its progress stream. A background worker processes the job independently.">
        <ArchitectureDiagram />
        <p className="mt-4 max-w-[68ch] text-sm leading-relaxed text-muted">
          The question is stored as a single PostgreSQL row that serves as both chat history and a pending job. When a worker claims a job, PostgreSQL locks that row so other workers skip it.
        </p>
        <div className="mt-5"><SubmitQuestionSequence /></div>
      </GuideSection>

      <GuideSection id="life-of-a-question" title={sections[1].label}
        summary="This question needs data from orders, products, delivery addresses, and payments. It also needs a clear definition of what counts as paid.">
        <blockquote className="max-w-[760px] rounded-2xl border border-edge bg-white px-4 py-4 font-medium sm:px-5">{commerceQuestion}</blockquote>
        <div className="mt-4 max-w-[68ch] space-y-4 text-base leading-relaxed text-muted">
          <p>QueryMind looks up the table and column names and the saved <Link to="/data/definitions?definition=captured_payments" className="rounded-sm font-medium text-accent underline underline-offset-2">Captured payments</Link> definition. It gives the model that context so the SQL sums payments marked as captured.</p>
          <p>Consider an order with two electronics items and one captured payment of ₹2,000. A join between items and payments can produce two copies of the payment and report ₹4,000. The reference SQL first finds orders that include electronics, then adds each captured payment once.</p>
          <p>If the question is ambiguous, QueryMind can ask for clarification. When it runs a query, it builds the answer from the returned rows and saves the executed SQL and the version of any business definition it used.</p>
        </div>
      </GuideSection>

      <GuideSection id="data-model" title={sections[2].label}
        summary="These entity-relationship diagrams show how marketplace records connect and how QueryMind stores chat messages and progress.">
        <DataModelDiagrams />
        <Link to="/data" className="mt-4 inline-flex rounded-sm text-sm font-medium text-accent underline underline-offset-2">Explore the marketplace schema</Link>
      </GuideSection>

      <GuideSection id="database-safeguards" title={sections[3].label}
        summary="QueryMind checks the generated SQL before running it. PostgreSQL enforces read-only access and a statement timeout during execution.">
        <dl className="grid gap-3 sm:grid-cols-2 sm:gap-4">
          {safeguards.map(({ title, detail }) => (
            <div key={title} className="rounded-2xl border border-edge bg-white p-4 sm:p-5">
              <dt className="text-base font-semibold tracking-tight">{title}</dt>
              <dd className="mt-1.5 text-sm leading-relaxed text-muted">{detail}</dd>
            </div>
          ))}
        </dl>
      </GuideSection>

      <GuideSection id="chat-and-follow-ups" title={sections[4].label}
        summary="The browser sends the question in one HTTP request, then opens a server-sent events (SSE) stream. FastAPI uses that stream to send the generated SQL, progress, and the final result as they become available.">
        <div className="max-w-[68ch] space-y-4 text-base leading-relaxed text-muted">
          <p>The worker saves each update with a sequence number and keeps running if the browser disconnects. If the browser received event 2 before losing the connection, it can reconnect and receive the updates from event 3 onward.</p>
          <p>A timeout can also happen while submitting the question. The browser can resend it with the same request ID, called an <strong className="font-semibold text-ink">idempotency key</strong>. If the first request already created a job, FastAPI returns that job instead of starting the query again.</p>
        </div>
        <div className="mt-5"><ReconnectSequence /></div>
        <details className="mt-5 max-w-[760px] rounded-2xl border border-edge bg-white">
          <summary className="cursor-pointer rounded-2xl px-4 py-3 text-sm font-semibold">See a sample event replay</summary>
          <div className="border-t border-edge px-4 py-3">
            <p className="text-sm leading-relaxed text-muted">This shortened example shows what the browser receives when it reconnects after SQL validation.</p>
            <pre className="mt-3 overflow-x-auto rounded-xl bg-panel p-3.5 font-mono text-xs leading-relaxed"><code>{
              'id: 3\nevent: running\ndata: {"attempt":1}\n\nid: 4\nevent: answer_ready\ndata: {"answer":"The table shows the 12 result rows."}'
            }</code></pre>
          </div>
        </details>
      </GuideSection>

      <GuideSection id="measuring-quality" title={sections[5].label}
        summary="For each answerable question, the benchmark compares the rows QueryMind returned with the results of hand-written SQL. It also checks whether QueryMind asked for clarification when the question needed it.">
        <div className="overflow-x-auto rounded-2xl border border-edge bg-white">
          <table className="w-full min-w-[20rem] text-left text-sm">
            <caption className="sr-only">Recorded benchmark results on two snapshots</caption>
            <thead className="border-b border-edge bg-panel/75">
              <tr>{["Question set", "Exact results", "Correct clarifications"].map((heading) => <th key={heading} scope="col" className="px-3.5 py-3 font-semibold sm:px-5">{heading}</th>)}</tr>
            </thead>
            <tbody className="divide-y divide-edge">
              {benchmark.map(({ suite, results, clarification }) => (
                <tr key={suite}>
                  <th scope="row" className="px-3.5 py-3 font-medium sm:px-5">{suite}</th>
                  <td className="px-3.5 py-3 sm:px-5">{results}</td>
                  <td className="px-3.5 py-3 sm:px-5">{clarification}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-xs leading-relaxed text-muted">Each question was tested on two versions of the synthetic marketplace dataset using GPT-OSS 20B. The counts in the table include both runs.</p>
        <div className="mt-5 rounded-2xl border border-edge bg-panel/75 p-4 sm:p-5">
          <h3 className="text-sm font-semibold">One failure the benchmark caught</h3>
          <p className="mt-2 max-w-[68ch] text-sm leading-relaxed text-muted">One query for payments after refunds filtered on the refund date. That dropped payments that had never been refunded, so the query ran successfully and gave a total that was too low. The reference SQL summed captured payments and refunds separately, then subtracted the refunds.</p>
        </div>
      </GuideSection>
    </GuideLayout>
  )
}
