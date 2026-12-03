import "@fontsource-variable/dm-sans"
import "@fontsource-variable/jetbrains-mono"
import "./styles.css"
import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom"
import { ChatPage } from "./chat/ChatPage"
import { WorkspaceLayout } from "./layout/WorkspaceLayout"

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Navigate to="/chat" replace />} />
        <Route element={<WorkspaceLayout />}>
          <Route path="/chat/:chatId?" element={<ChatPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/chat" replace />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
)
