import { useCallback, useEffect, useMemo, useState } from "react";
import { fetchHotspots, fetchTickets, updateTicketStatus } from "../api";
import type { Copy } from "../i18n";
import {
  CATEGORIES,
  PRIORITIES,
  STATUSES,
  type HotspotStats,
  type Ticket,
  type TicketStatus,
} from "../types";

interface AdminDashboardProps {
  t: Copy;
  onSlowChange: (slow: boolean) => void;
}

function formatLocation(ticket: Ticket, t: Copy): string {
  const parts: string[] = [];
  if (ticket.building) parts.push(ticket.building);
  if (ticket.floor) parts.push(`${t.floorPrefix} ${ticket.floor}`);
  if (ticket.room) parts.push(`${t.roomPrefix} ${ticket.room}`);
  return parts.length ? parts.join(" · ") : t.notSpecified;
}

export default function AdminDashboard({ t, onSlowChange }: AdminDashboardProps) {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [stats, setStats] = useState<HotspotStats | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [category, setCategory] = useState("");
  const [priority, setPriority] = useState("");
  const [status, setStatus] = useState("");
  const [building, setBuilding] = useState("");
  const [flaggedOnly, setFlaggedOnly] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ticketRows, hotspotStats] = await Promise.all([
        fetchTickets(
          {
            category: category || undefined,
            priority: priority || undefined,
            status: status || undefined,
            building: building || undefined,
            possible_duplicate: flaggedOnly ? true : undefined,
          },
          onSlowChange
        ),
        fetchHotspots(onSlowChange),
      ]);
      setTickets(ticketRows);
      setStats(hotspotStats);
    } catch {
      setError(t.backendError);
    } finally {
      setLoading(false);
    }
  }, [category, priority, status, building, flaggedOnly, onSlowChange, t.backendError]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const buildingOptions = useMemo(() => {
    if (!stats) return [];
    return stats.by_building
      .map((b) => b.building)
      .filter((b): b is string => Boolean(b) && b !== "Unknown");
  }, [stats]);

  const duplicateTickets = useMemo(
    () =>
      tickets.filter(
        (item) => item.reporter_count > 1 || item.possible_duplicate_of !== null
      ),
    [tickets]
  );

  const flaggedTotal = useMemo(
    () => tickets.filter((item) => item.possible_duplicate_of !== null).length,
    [tickets]
  );

  async function handleStatusChange(id: number, nextStatus: TicketStatus) {
    setError(null);
    try {
      await updateTicketStatus(id, nextStatus, onSlowChange);
      await loadData();
    } catch {
      setError(t.saveStatusFailed);
    }
  }

  return (
    <section className="stack">
      <div className="row-between">
        <h2 className="page-heading">{t.adminTitle}</h2>
        <button
          type="button"
          className="btn btn-ghost btn-sm"
          onClick={() => void loadData()}
          disabled={loading}
        >
          {loading ? t.loading : t.refreshBtn}
        </button>
      </div>

      {error && <div className="banner banner-error">{error}</div>}

      {stats && (
        <div className="kpi-grid">
          <div className="kpi-card">
            <span className="meta-label">{t.totalTickets}</span>
            <strong className="kpi-num">{stats.total_tickets}</strong>
          </div>
          <div className="kpi-card">
            <span className="meta-label">{t.openTickets}</span>
            <strong className="kpi-num">{stats.open_tickets}</strong>
          </div>
          <div className="kpi-card">
            <span className="meta-label">{t.totalReports}</span>
            <strong className="kpi-num">{stats.total_reports}</strong>
          </div>
          <div className="kpi-card">
            <span className="meta-label">{t.flaggedCount}</span>
            <strong className="kpi-num">{flaggedTotal}</strong>
          </div>
        </div>
      )}

      {stats && (stats.by_building.length > 0 || stats.by_category.length > 0) && (
        <div className="two-col">
          <div className="card stack-sm">
            <h3 className="card-title">
              {t.hotspotsTitle} · {t.byBuilding}
            </h3>
            <table className="mini-table">
              <thead>
                <tr>
                  <th>{t.filterBuilding}</th>
                  <th className="num">{t.ticketsCol}</th>
                  <th className="num">{t.reportsCol}</th>
                </tr>
              </thead>
              <tbody>
                {stats.by_building.map((row) => (
                  <tr key={row.building || "unknown"}>
                    <td>{row.building || t.notSpecified}</td>
                    <td className="num">{row.ticket_count}</td>
                    <td className="num">{row.reporter_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="card stack-sm">
            <h3 className="card-title">
              {t.hotspotsTitle} · {t.byCategory}
            </h3>
            <table className="mini-table">
              <thead>
                <tr>
                  <th>{t.filterCategory}</th>
                  <th className="num">{t.ticketsCol}</th>
                  <th className="num">{t.reportsCol}</th>
                </tr>
              </thead>
              <tbody>
                {stats.by_category.map((row) => (
                  <tr key={row.category || "other"}>
                    <td>
                      {t.categoryLabels[row.category || "other"] || row.category}
                    </td>
                    <td className="num">{row.ticket_count}</td>
                    <td className="num">{row.reporter_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="card stack-sm">
        <div className="filter-grid">
          <label className="filter-field">
            <span>{t.filterCategory}</span>
            <select
              className="select"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option value="">{t.allOption}</option>
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {t.categoryLabels[c] || c}
                </option>
              ))}
            </select>
          </label>

          <label className="filter-field">
            <span>{t.filterPriority}</span>
            <select
              className="select"
              value={priority}
              onChange={(e) => setPriority(e.target.value)}
            >
              <option value="">{t.allOption}</option>
              {PRIORITIES.map((p) => (
                <option key={p} value={p}>
                  {t.priorityLabels[p] || p}
                </option>
              ))}
            </select>
          </label>

          <label className="filter-field">
            <span>{t.filterStatus}</span>
            <select
              className="select"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
            >
              <option value="">{t.allOption}</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t.statusLabels[s] || s}
                </option>
              ))}
            </select>
          </label>

          <label className="filter-field">
            <span>{t.filterBuilding}</span>
            <select
              className="select"
              value={building}
              onChange={(e) => setBuilding(e.target.value)}
            >
              <option value="">{t.allOption}</option>
              {buildingOptions.map((b) => (
                <option key={b} value={b}>
                  {b}
                </option>
              ))}
            </select>
          </label>
        </div>

        <label className="checkbox-row">
          <input
            type="checkbox"
            checked={flaggedOnly}
            onChange={(e) => setFlaggedOnly(e.target.checked)}
          />
          <span>{t.filterFlaggedOnly}</span>
        </label>
      </div>

      <div className="card stack-sm">
        <h3 className="card-title">{t.dupGroupsTitle}</h3>
        {duplicateTickets.length === 0 ? (
          <p className="muted small">{t.dupGroupsEmpty}</p>
        ) : (
          duplicateTickets.map((item) => (
            <div key={`dup-${item.id}`} className="dup-item">
              <div className="row-between">
                <strong>
                  #{item.id} · {t.categoryLabels[item.category] || item.category}
                </strong>
                {item.possible_duplicate_of ? (
                  <span className="badge badge-warn">
                    {t.flaggedBadge} → #{item.possible_duplicate_of}
                  </span>
                ) : (
                  <span className="badge badge-info">
                    {t.mergedBadge} ×{item.reporter_count}
                  </span>
                )}
              </div>
              <p className="small">{item.transcript}</p>
              <p className="muted small">
                {formatLocation(item, t)}
                {item.duplicate_score !== null
                  ? ` · ${t.similarity}: ${item.duplicate_score.toFixed(2)}`
                  : ""}
              </p>
            </div>
          ))
        )}
      </div>

      <div className="stack-sm">
        <h3 className="card-title">{t.allTicketsTitle}</h3>
        {tickets.length === 0 ? (
          <div className="card muted">{t.noTicketsMatch}</div>
        ) : (
          tickets.map((ticket) => (
            <article key={ticket.id} className="card stack-sm">
              <div className="row-between">
                <strong>
                  #{ticket.id} ·{" "}
                  {t.categoryLabels[ticket.category] || ticket.category}
                </strong>
                <select
                  aria-label={`${t.status} #${ticket.id}`}
                  className="select select-compact"
                  value={ticket.status}
                  onChange={(e) =>
                    void handleStatusChange(
                      ticket.id,
                      e.target.value as TicketStatus
                    )
                  }
                >
                  {STATUSES.map((s) => (
                    <option key={s} value={s}>
                      {t.statusLabels[s] || s}
                    </option>
                  ))}
                </select>
              </div>
              <p className="ticket-text">{ticket.transcript}</p>
              <div className="badge-row">
                <span className={`badge priority-${ticket.priority}`}>
                  {t.priorityLabels[ticket.priority] || ticket.priority}
                </span>
                <span className="badge badge-neutral">
                  {formatLocation(ticket, t)}
                </span>
                <span className="badge badge-info">
                  {t.reporters}: {ticket.reporter_count}
                </span>
                <span className="badge badge-neutral">
                  {t.confidence}: {Math.round(ticket.category_confidence * 100)}%
                </span>
                {ticket.possible_duplicate_of && (
                  <span className="badge badge-warn">
                    {t.possibleDupOf} #{ticket.possible_duplicate_of}
                  </span>
                )}
              </div>
            </article>
          ))
        )}
      </div>
    </section>
  );
}
