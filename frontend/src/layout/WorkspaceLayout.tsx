import * as Dialog from "@radix-ui/react-dialog"
import { IconArrowUpRight, IconDatabase, IconMenu2, IconMessage, IconPlus, IconTrash, IconX } from "@tabler/icons-react"
import { useCallback, useEffect, useRef, useState, type Ref } from "react"
import { Link, NavLink, Outlet, useMatch, useNavigate } from "react-router-dom"
import { type Chat, deleteChat, listChats } from "../chat/api"
import { Brand } from "./Brand"

export function WorkspaceLayout() {
  const navigate = useNavigate()
  const chatId = useMatch("/chat/:chatId")?.params.chatId
  const isData = useMatch("/data/*") !== null
  const [chats, setChats] = useState<Chat[]>([])
  const [historyError, setHistoryError] = useState(false)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [chatToDelete, setChatToDelete] = useState<Chat>()
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState("")
  const historyRequest = useRef(0)
  const deleteButton = useRef<HTMLButtonElement>(null)
  const newChatLink = useRef<HTMLAnchorElement>(null)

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

  function confirmDelete(chat: Chat, trigger: HTMLButtonElement) {
    deleteButton.current = trigger
    setDeleteError("")
    setChatToDelete(chat)
  }

  async function removeChat() {
    if (!chatToDelete || deleting) return
    const { id } = chatToDelete
    setDeleting(true)
    setDeleteError("")
    try {
      await deleteChat(id)
      setChats((current) => current.filter((chat) => chat.id !== id))
      setChatToDelete(undefined)
      setDrawerOpen(false)
      if (chatId === id) navigate("/chat", { replace: true })
      refreshHistory()
    } catch (error) {
      setDeleteError(error instanceof Error ? error.message : "Could not delete the chat. Try again.")
    } finally {
      setDeleting(false)
    }
  }

  const history = { chats, chatId, historyError, onRetry: refreshHistory, onDelete: confirmDelete }

  return (
    <div className="workspace-shell grid h-dvh grid-cols-1 grid-rows-[minmax(0,1fr)] overflow-clip bg-paper md:grid-cols-[222px_minmax(0,1fr)] xl:grid-cols-[248px_minmax(0,1fr)]">
      <aside className="hidden min-h-0 border-r border-edge bg-panel md:block">
        <Sidebar {...history} newChatLink={newChatLink} />
      </aside>
      <div className="flex min-h-0 min-w-0 flex-col">
        <header className="flex h-14 shrink-0 items-center gap-3 border-b border-edge bg-paper/95 px-4 sm:px-6">
          <Dialog.Root open={drawerOpen} onOpenChange={setDrawerOpen}>
            <Dialog.Trigger asChild>
              <button aria-label="Open chat history" className="grid size-9 place-items-center rounded-lg hover:bg-selected md:hidden">
                <IconMenu2 size={19} stroke={1.5} />
              </button>
            </Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Overlay className="fixed inset-0 z-20 bg-black/25 md:hidden" />
              <Dialog.Content className="fixed inset-y-0 left-0 z-30 w-[min(83vw,285px)] border-r border-edge bg-panel shadow-xl md:hidden">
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
          <p className="min-w-0 flex-1 truncate text-sm font-semibold">
            {isData ? "Browse data" : chats.find((chat) => chat.id === chatId)?.title ?? (chatId ? "Conversation" : "New chat")}
          </p>
          <span className="inline-flex shrink-0 items-center gap-1.5 text-xs text-muted"><span className="size-1.5 rounded-full bg-accent" aria-hidden="true" /> Marketplace sample</span>
        </header>
        <Outlet context={refreshHistory} />
      </div>
      <Dialog.Root open={Boolean(chatToDelete)} onOpenChange={(open) => {
        if (!open && !deleting) setChatToDelete(undefined)
      }}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-40 bg-black/30" />
          <Dialog.Content className="fixed inset-x-3 top-1/2 z-50 mx-auto max-w-sm -translate-y-1/2 rounded-xl border border-edge bg-white p-5 shadow-xl"
            onCloseAutoFocus={(event) => {
              event.preventDefault()
              if (deleteButton.current?.isConnected) deleteButton.current.focus()
              else newChatLink.current?.focus()
            }}>
            <Dialog.Title className="font-semibold">Delete chat?</Dialog.Title>
            <Dialog.Description className="mt-2 text-sm text-muted wrap-anywhere">
              “{chatToDelete?.title}” and its messages will be removed from your history.
            </Dialog.Description>
            {deleteError && <p role="alert" className="mt-3 text-sm text-error">{deleteError}</p>}
            <div className="mt-5 flex justify-end gap-2">
              <Dialog.Close disabled={deleting} className="rounded-md border border-edge px-3 py-2 text-sm font-medium hover:bg-selected">
                Cancel
              </Dialog.Close>
              <button type="button" onClick={() => void removeChat()} disabled={deleting}
                className="rounded-md bg-error px-3 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50">
                {deleting ? "Deleting…" : "Delete chat"}
              </button>
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  )
}

type SidebarProps = {
  chats: Chat[]
  chatId?: string
  historyError: boolean
  onRetry: () => void
  onDelete: (chat: Chat, trigger: HTMLButtonElement) => void
  onNavigate?: () => void
  newChatLink?: Ref<HTMLAnchorElement>
}

function Sidebar({ chats, chatId, historyError, onRetry, onDelete, onNavigate, newChatLink }: SidebarProps) {
  return (
    <div className="flex h-full min-h-0 flex-col px-4 pt-5 pb-4">
      <div className="mb-8 ml-1"><Brand /></div>
      <Link
        ref={newChatLink}
        to="/chat"
        onClick={onNavigate}
        className="brand-action mb-1.5 flex h-10 items-center gap-2.5 rounded-[10px] px-3 text-sm font-medium"
      >
        <IconPlus size={17} stroke={1.5} /> New chat
      </Link>
      <NavLink
        to="/data"
        onClick={onNavigate}
        className="mb-7 flex h-10 items-center gap-2.5 rounded-[9px] px-3 text-sm text-muted hover:bg-white hover:text-ink aria-[current=page]:bg-accent-soft aria-[current=page]:text-accent"
      >
        <IconDatabase size={17} stroke={1.5} aria-hidden="true" /> Browse data
      </NavLink>
      <nav aria-label="Recent chats" className="min-h-0 flex-1 overflow-y-auto">
        <h2 className="mb-2 px-2.5 text-xs font-semibold text-muted">Recent chats</h2>
        {historyError && (
          <button onClick={() => onRetry()} className="px-2 text-left text-[13px] text-error underline">Retry loading history</button>
        )}
        {!historyError && chats.length === 0 && <p className="px-2 text-[13px] text-muted">No chats yet</p>}
        {chats.map((chat) => (
          <div key={chat.id} className="group mb-0.5 flex min-w-0 items-center rounded-lg hover:bg-accent-soft/75 has-[[aria-current=page]]:bg-white has-[[aria-current=page]]:shadow-sm">
            <Link
              to={`/chat/${chat.id}`}
              onClick={onNavigate}
              title={chat.title}
              aria-current={chat.id === chatId ? "page" : undefined}
              className="flex min-w-0 flex-1 items-center gap-2 rounded-lg px-2.5 py-2 text-[13px] text-muted aria-[current=page]:font-semibold aria-[current=page]:text-ink"
            >
              <IconMessage size={14} className="shrink-0 text-accent" aria-hidden="true" /><span className="truncate">{chat.title}</span>
            </Link>
            <button
              type="button"
              aria-label={`Delete chat: ${chat.title}`}
              onClick={(event) => onDelete(chat, event.currentTarget)}
              className="mr-1 grid size-8 shrink-0 place-items-center rounded-md text-muted hover:bg-edge hover:text-error pointer-fine:opacity-0 group-hover:opacity-100 focus-visible:opacity-100"
            >
              <IconTrash size={15} stroke={1.6} />
            </button>
          </div>
        ))}
      </nav>
      <div className="mt-3 border-t border-edge pt-3">
        <Link to="/" onClick={onNavigate} className="inline-flex items-center gap-2 rounded-sm px-2.5 py-1.5 text-sm text-muted hover:text-ink">
          About QueryMind <IconArrowUpRight size={14} aria-hidden="true" />
        </Link>
      </div>
    </div>
  )
}
