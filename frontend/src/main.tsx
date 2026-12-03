import "@fontsource-variable/dm-sans"
import "@fontsource-variable/jetbrains-mono"
import "./styles.css"
import { lazy, StrictMode, Suspense } from "react"
import { createRoot } from "react-dom/client"
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom"
import { ChatPage } from "./chat/ChatPage"
import { PageLoader } from "./components/QueryLoaders"
import LandingPage from "./landing/LandingPage"
import { WorkspaceLayout } from "./layout/WorkspaceLayout"

const DataPage = lazy(() => import("./schema/DataPage"))
const HowItWorksPage = lazy(() => import("./guides/HowItWorksPage"))
const SystemDesignPage = lazy(() => import("./guides/SystemDesignPage"))

function RedirectTo({ pathname }: { pathname: string }) {
  const { search, hash } = useLocation()
  return <Navigate to={{ pathname, search, hash }} replace />
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/querymind" element={<LandingPage />} />
        <Route element={<Suspense fallback={<PageLoader label="Opening guide…" className="min-h-dvh" />}><Outlet /></Suspense>}>
          <Route path="/how-it-works" element={<HowItWorksPage />} />
          <Route path="/system-design" element={<SystemDesignPage />} />
        </Route>
        <Route path="/querymind/how-it-works" element={<RedirectTo pathname="/how-it-works" />} />
        <Route path="/querymind/system-design" element={<RedirectTo pathname="/system-design" />} />
        <Route path="/interface" element={<Navigate to="/chat" replace />} />
        <Route element={<WorkspaceLayout />}>
          <Route path="/chat/:chatId?" element={<ChatPage />} />
          <Route
            path="/data/:view?"
            element={
              <Suspense fallback={<PageLoader label="Opening marketplace data…" className="min-h-0 flex-1" />}>
                <DataPage />
              </Suspense>
            }
          />
          <Route path="/schema" element={<RedirectTo pathname="/data" />} />
        </Route>
        <Route path="*" element={<Navigate to="/chat" replace />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
)
