import { useCallback, useState } from "react";
import AdminDashboard from "./components/AdminDashboard";
import ComplaintPage from "./components/ComplaintPage";
import MyTicketsPage from "./components/MyTicketsPage";
import { getCopy } from "./i18n";
import type { Lang } from "./types";

type Tab = "report" | "mine" | "admin";

const STORAGE_KEY = "awaaz_my_ticket_ids";

function readStoredIds(): number[] {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((x): x is number => typeof x === "number" && x > 0);
  } catch {
    return [];
  }
}

export default function App() {
  const [lang, setLang] = useState<Lang>("en");
  const [tab, setTab] = useState<Tab>("report");
  const [trackedIds, setTrackedIds] = useState<number[]>(readStoredIds);
  const [isSlow, setIsSlow] = useState(false);

  const t = getCopy(lang);

  const handleTicketTracked = useCallback((id: number) => {
    setTrackedIds((prev) => {
      const next = prev.includes(id) ? prev : [id, ...prev];
      try {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage quota errors in private browsing.
      }
      return next;
    });
  }, []);

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="header-inner">
          <div>
            <h1 className="brand">{t.appName}</h1>
            <p className="tagline">{t.tagline}</p>
          </div>
          <button
            type="button"
            className="lang-toggle"
            onClick={() => setLang((prev) => (prev === "en" ? "hi" : "en"))}
          >
            {lang === "en" ? "हिंदी" : "English"}
          </button>
        </div>

        <nav className="nav-tabs" aria-label="Main navigation">
          <button
            type="button"
            className={`nav-tab ${tab === "report" ? "active" : ""}`}
            onClick={() => setTab("report")}
          >
            {t.navSubmit}
          </button>
          <button
            type="button"
            className={`nav-tab ${tab === "mine" ? "active" : ""}`}
            onClick={() => setTab("mine")}
          >
            {t.navMine}
            {trackedIds.length > 0 ? ` (${trackedIds.length})` : ""}
          </button>
          <button
            type="button"
            className={`nav-tab ${tab === "admin" ? "active" : ""}`}
            onClick={() => setTab("admin")}
          >
            {t.navAdmin}
          </button>
        </nav>
      </header>

      <main className="main-content">
        {isSlow && <div className="banner banner-info">{t.wakingUp}</div>}

        {tab === "report" && (
          <ComplaintPage
            t={t}
            onSlowChange={setIsSlow}
            onTicketTracked={handleTicketTracked}
          />
        )}
        {tab === "mine" && (
          <MyTicketsPage
            t={t}
            trackedIds={trackedIds}
            onTicketTracked={handleTicketTracked}
            onSlowChange={setIsSlow}
          />
        )}
        {tab === "admin" && (
          <AdminDashboard t={t} onSlowChange={setIsSlow} />
        )}
      </main>
    </div>
  );
}
