import { Fragment } from "react"

type Entity = { name: string; fields: string[] }
type Relationship = { left: string; right: string }

const exactlyOne = "1"
const zeroOrMore = "0..*"
const oneToMany = { left: exactlyOne, right: zeroOrMore }
const manyToOne = { left: zeroOrMore, right: exactlyOne }
const figureStyle = "rounded-2xl border border-edge bg-panel/75 p-4 sm:p-5"
const captionStyle = "mt-4 text-sm leading-relaxed text-muted"

function EntityDiagram({ title, entities, relationships, caption }: {
  title: string
  entities: Entity[]
  relationships: Relationship[]
  caption: string
}) {
  return (
    <figure className={figureStyle}>
      <h3 className="text-sm font-semibold">{title}</h3>
      <div className="mt-4 flex flex-col md:flex-row md:items-stretch">
        {entities.map(({ name, fields }, index) => {
          const relationship = relationships[index]
          return (
            <Fragment key={name}>
              <div className="min-w-0 flex-1 overflow-hidden rounded-xl border border-edge bg-white">
                <p className="border-b border-edge bg-accent-soft/75 px-3 py-2 font-mono text-xs font-semibold break-words text-ink">{name}</p>
                <ul className="space-y-1.5 px-3 py-2.5 font-mono text-xs break-words text-muted">
                  {fields.map((field) => <li key={field}>{field}</li>)}
                </ul>
              </div>
              {relationship && (
                <div className="flex h-10 shrink-0 flex-col items-center justify-center font-mono text-[11px] text-accent md:h-auto md:w-13 md:flex-row"
                  aria-label={`${name} (${relationship.left}) to ${entities[index + 1].name} (${relationship.right})`}
                  role="img">
                  <span aria-hidden="true">{relationship.left}</span>
                  <span aria-hidden="true" className="w-px flex-1 bg-accent/50 md:h-px md:w-auto md:min-w-2" />
                  <span aria-hidden="true">{relationship.right}</span>
                </div>
              )}
            </Fragment>
          )
        })}
      </div>
      <figcaption className={captionStyle}>{caption}</figcaption>
    </figure>
  )
}

export function DataModelDiagrams() {
  return (
    <div className="space-y-4">
      <EntityDiagram
        title="Marketplace orders and payments"
        entities={[
          { name: "payments", fields: ["PK id", "FK order_id", "status", "amount_inr"] },
          { name: "orders", fields: ["PK id", "ordered_at", "status"] },
          { name: "order_items", fields: ["PK/FK order_id", "PK line_number", "FK product_id", "quantity"] },
          { name: "products", fields: ["PK id", "category"] },
        ]}
        relationships={[manyToOne, oneToMany, manyToOne]}
        caption="An order can have several payments and several order items. Each item refers to one product. This is the part of the schema behind the duplicate-payment example."
      />
      <EntityDiagram
        title="Chat history and progress events"
        entities={[
          { name: "conversations", fields: ["PK id", "title"] },
          { name: "turns", fields: ["PK id", "FK conversation_id", "question", "status"] },
          { name: "turn_events", fields: ["PK/FK turn_id", "PK sequence", "kind", "data"] },
        ]}
        relationships={[oneToMany, oneToMany]}
        caption="A conversation contains turns. Each turn holds a question and its job status. The pair of turn ID and sequence number identifies one progress event."
      />
      <p className="text-xs leading-relaxed text-muted">
        PK means primary key. FK means foreign key. A relationship end marked 1 means exactly one, and 0..* means zero or more.
      </p>
    </div>
  )
}

const participants = ["Browser", "FastAPI", "Chat DB", "Worker"] as const
type Participant = typeof participants[number]
type Message = { from: Participant; to: Participant; label: string; response?: boolean }

function SequenceDiagram({ title, messages, caption }: { title: string; messages: Message[]; caption: string }) {
  return (
    <figure className={figureStyle}>
      <h3 className="text-sm font-semibold">{title}</h3>
      <div className="relative mt-4">
        <div aria-hidden="true" className="absolute inset-0 grid grid-cols-4">
          {participants.map((participant) => (
            <span key={participant} className="h-full justify-self-center border-l border-dashed border-edge" />
          ))}
        </div>
        <div aria-hidden="true" className="relative grid grid-cols-4 gap-1.5 sm:gap-3">
          {participants.map((participant) => (
            <div key={participant} className="rounded-md border border-edge bg-white px-1 py-2 text-center text-xs font-semibold">{participant}</div>
          ))}
        </div>
        <ol className="relative space-y-1.5 pt-2 pb-2">
          {messages.map(({ from, to, label, response }) => {
            const start = participants.indexOf(from)
            const end = participants.indexOf(to)
            return (
              <li key={label} className="grid grid-cols-4">
                <span className="sr-only">{from} to {to}. {label}</span>
                <div aria-hidden="true" className="flex min-w-0 flex-col items-center justify-end gap-0.5"
                  style={{ gridColumn: `${Math.min(start, end) + 1} / ${Math.max(start, end) + 2}` }}>
                  <span className="max-w-full rounded-sm bg-panel px-1 py-0.5 text-center text-[11px] leading-tight text-ink sm:text-xs">{label}</span>
                  <span className={`relative mx-[3px] h-0 border-t border-accent/70 ${response ? "border-dashed" : ""} ${start < end ? "after:right-0 after:rotate-45" : "after:left-0 after:-rotate-135"} after:absolute after:-top-[4px] after:size-[7px] after:border-t after:border-r after:border-accent/80`}
                    style={{ width: `calc(${Math.abs(start - end) / (Math.abs(start - end) + 1) * 100}% - 6px)` }} />
                </div>
              </li>
            )
          })}
        </ol>
      </div>
      <figcaption className={captionStyle}>{caption}</figcaption>
    </figure>
  )
}

export function SubmitQuestionSequence() {
  return (
    <SequenceDiagram title="Submit a question and receive the answer"
      messages={[
        { from: "Browser", to: "FastAPI", label: "POST question" },
        { from: "FastAPI", to: "Chat DB", label: "Save queued turn" },
        { from: "FastAPI", to: "Browser", label: "202 Accepted and stream URL", response: true },
        { from: "Browser", to: "FastAPI", label: "Open event stream" },
        { from: "Worker", to: "Chat DB", label: "Claim queued turn" },
        { from: "Worker", to: "Chat DB", label: "Save progress and result" },
        { from: "FastAPI", to: "Chat DB", label: "Read saved events" },
        { from: "FastAPI", to: "Browser", label: "Stream progress and answer", response: true },
      ]}
      caption="The worker generates, checks, and runs the SQL after claiming the turn. FastAPI reads saved events while the worker is running."
    />
  )
}

export function ReconnectSequence() {
  return (
    <SequenceDiagram title="Resume a stream after a disconnect"
      messages={[
        { from: "FastAPI", to: "Browser", label: "Deliver event 2", response: true },
        { from: "Worker", to: "Chat DB", label: "Save events 3 and 4 during disconnect" },
        { from: "Browser", to: "FastAPI", label: "Reconnect with Last-Event-ID: 2" },
        { from: "FastAPI", to: "Chat DB", label: "Read events after 2" },
        { from: "FastAPI", to: "Browser", label: "Replay events 3 and 4", response: true },
      ]}
      caption="The browser continues from the last event it received. The worker keeps processing the original turn."
    />
  )
}
