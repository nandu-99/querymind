import { useOutletContext, useParams } from "react-router-dom"
import { ChatWorkspace } from "./ChatWorkspace"

export function ChatPage() {
  const { chatId } = useParams()
  const refreshHistory = useOutletContext<() => void>()
  return <ChatWorkspace key={chatId ?? "new"} chatId={chatId} onSubmitted={refreshHistory} />
}
