import "@fontsource-variable/dm-sans"
import "@fontsource-variable/jetbrains-mono"
import "./styles.css"
import { lazy, StrictMode, Suspense } from "react"
import { createRoot } from "react-dom/client"
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom"
import { ChatPage } from "./chat/ChatPage"
import LandingPage from "./landing/LandingPage"
import { WorkspaceLayout } from "./layout/WorkspaceLayout"

const DataPage = lazy(() => import("./schema/DataPage"))

function LegacySchemaRedirect() {
  const { search } = useLocation()
  return <Navigate to={{ pathname: "/data", search }} replace />
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/querymind" element={<LandingPage />} />
        <Route path="/interface" element={<Navigate to="/chat" replace />} />
        <Route element={<WorkspaceLayout />}>
          <Route path="/chat/:chatId?" element={<ChatPage />} />
          <Route
            path="/data/:view?"
            element={
              <Suspense fallback={<p role="status" className="px-7 py-6 text-sm text-muted">Loading schema…</p>}>
                <DataPage />
              </Suspense>
            }
          />
          <Route path="/schema" element={<LegacySchemaRedirect />} />
        </Route>
        <Route path="*" element={<Navigate to="/chat" replace />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
)
