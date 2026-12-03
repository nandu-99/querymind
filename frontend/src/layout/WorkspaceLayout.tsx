import * as Dialog from "@radix-ui/react-dialog"
import { IconDatabase, IconMenu2, IconPlus, IconX } from "@tabler/icons-react"
import { useCallback, useEffect, useRef, useState } from "react"
import { Link, NavLink, Outlet, useMatch } from "react-router-dom"
import { type Chat, listChats } from "../chat/api"

export function WorkspaceLayout() {
  const chatId = useMatch("/chat/:chatId")?.params.chatId
  const isData = useMatch("/data/*") !== null
  const [chats, setChats] = useState<Chat[]>([])
  const [historyError, setHistoryError] = useState(false)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const historyRequest = useRef(0)

  const refreshHistory = useCallback((signal?: AbortSignal) => {
    const request = ++historyRequest.current
    listChats(signal).then((items) => {
      if (signal?.aborted || request !== historyRequest.current) return
      setChats(items)
      setHistoryError(false)
    }).catch(() => {
      if (!signal?.aborted && request === historyRequest.current) setHistoryError(true)
    })
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    refreshHistory(controller.signal)
    return () => controller.abort()
  }, [chatId, refreshHistory])

  const history = { chats, chatId, historyError, onRetry: refreshHistory }

  return (
    <div className="grid h-dvh grid-cols-1 grid-rows-[minmax(0,1fr)] overflow-clip md:grid-cols-[15rem_minmax(0,1fr)]">
      <aside className="hidden min-h-0 border-r border-edge bg-panel md:block">
        <Sidebar {...history} />
      </aside>
      <div className="flex min-h-0 min-w-0 flex-col">
        <header className="flex h-13 shrink-0 items-center gap-3 border-b border-edge px-4 md:h-14 md:px-7">
          <Dialog.Root open={drawerOpen} onOpenChange={setDrawerOpen}>
            <Dialog.Trigger asChild>
              <button aria-label="Open chat history" className="grid size-9 place-items-center rounded-lg hover:bg-selected md:hidden">
                <IconMenu2 size={19} stroke={1.5} />
              </button>
            </Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Overlay className="fixed inset-0 z-20 bg-black/25 md:hidden" />
              <Dialog.Content className="fixed inset-y-0 left-0 z-30 w-[min(80vw,18rem)] border-r border-edge bg-panel md:hidden">
                <Dialog.Title className="sr-only">Chat history</Dialog.Title>
                <Dialog.Description className="sr-only">Open an existing chat or start a new one.</Dialog.Description>
                <Dialog.Close asChild>
                  <button aria-label="Close chat history" className="absolute top-3 right-3 grid size-9 place-items-center rounded-lg hover:bg-selected">
                    <IconX size={18} stroke={1.5} />
                  </button>
                </Dialog.Close>
                <Sidebar {...history} onNavigate={() => setDrawerOpen(false)} />
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
          <p className="min-w-0 flex-1 truncate text-sm font-medium">
            {isData ? "Data" : chats.find((chat) => chat.id === chatId)?.title ?? (chatId ? "Conversation" : "New chat")}
          </p>
          <span className="shrink-0 text-xs text-muted">Marketplace demo</span>
        </header>
        <Outlet context={refreshHistory} />
      </div>
    </div>
  )
}

type SidebarProps = {
  chats: Chat[]
  chatId?: string
  historyError: boolean
  onRetry: () => void
  onNavigate?: () => void
}

function Sidebar({ chats, chatId, historyError, onRetry, onNavigate }: SidebarProps) {
  return (
    <div className="flex h-full flex-col px-4 pt-5 pb-4">
      <Link to="/chat" onClick={onNavigate} className="mb-7 w-fit rounded px-2 text-[22px] font-semibold tracking-tight">
        QueryMind
      </Link>
      <Link
        to="/chat"
        onClick={onNavigate}
        className="mb-2 flex h-9 items-center gap-2.5 rounded-[8px] border border-edge bg-white px-2.5 text-[13px] font-medium hover:bg-selected"
      >
        <IconPlus size={17} stroke={1.5} /> New chat
      </Link>
      <NavLink
        to="/data"
        onClick={onNavigate}
        className="mb-6 flex h-9 items-center gap-2.5 rounded-[8px] px-2.5 text-[13px] text-muted hover:bg-selected hover:text-ink aria-[current=page]:bg-selected aria-[current=page]:font-medium aria-[current=page]:text-ink"
      >
        <IconDatabase size={17} stroke={1.5} /> Data
      </NavLink>
      <nav aria-label="Recent chats" className="min-h-0 flex-1 overflow-y-auto">
        <p className="mb-2 px-2 text-xs font-medium text-muted">Recent chats</p>
        {historyError && (
          <button onClick={() => onRetry()} className="px-2 text-left text-[13px] text-error underline">Retry loading history</button>
        )}
        {!historyError && chats.length === 0 && <p className="px-2 text-[13px] text-muted">No chats yet</p>}
        {chats.map((chat) => (
          <Link
            key={chat.id}
            to={`/chat/${chat.id}`}
            onClick={onNavigate}
            title={chat.title}
            aria-current={chat.id === chatId ? "page" : undefined}
            className="mb-0.5 block truncate rounded-[7px] px-2 py-2 text-[13px] hover:bg-selected aria-[current=page]:bg-selected aria-[current=page]:font-medium"
          >
            {chat.title}
          </Link>
        ))}
      </nav>
    </div>
  )
}
