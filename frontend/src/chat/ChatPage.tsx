import { useOutletContext, useParams, useSearchParams } from "react-router-dom"
import { ChatWorkspace } from "./ChatWorkspace"

export function ChatPage() {
  const { chatId } = useParams()
  const [params] = useSearchParams()
  const initialQuestion = chatId ? "" : params.get("q")?.slice(0, 4000) ?? ""
  const refreshHistory = useOutletContext<() => void>()
  return <ChatWorkspace key={chatId ?? `new:${initialQuestion}`} chatId={chatId} initialQuestion={initialQuestion} onSubmitted={refreshHistory} />
}
