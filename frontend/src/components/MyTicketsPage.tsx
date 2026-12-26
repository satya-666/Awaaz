import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchTicketById } from "../api";
import type { Copy } from "../i18n";
import type { Ticket } from "../types";

interface MyTicketsPageProps {
  t: Copy;
  trackedIds: number[];
  onTicketTracked: (id: number) => void;
  onSlowChange: (slow: boolean) => void;
}

function formatLocation(ticket: Ticket, t: Copy): string {
  const parts: string[] = [];
  if (ticket.building) parts.push(ticket.building);
  if (ticket.floor) parts.push(`${t.floorPrefix} ${ticket.floor}`);
  if (ticket.room) parts.push(`${t.roomPrefix} ${ticket.room}`);
  return parts.length ? parts.join(" · ") : t.notSpecified;
}

export default function MyTicketsPage({
  t,
  trackedIds,
  onTicketTracked,
  onSlowChange,
}: MyTicketsPageProps) {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lookupInput, setLookupInput] = useState("");

  const loadTracked = useCallback(async () => {
    if (trackedIds.length === 0) {
      setTickets([]);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const results = await Promise.all(
        trackedIds.map(async (id) => {
          try {
            return await fetchTicketById(id, onSlowChange);
          } catch (err) {
            if (err instanceof ApiError && err.status === 404) return null;
            throw err;
          }
        })
      );
      setTickets(results.filter((x): x is Ticket => x !== null));
    } catch {
      setError(t.backendError);
    } finally {
      setLoading(false);
    }
  }, [trackedIds, onSlowChange, t.backendError]);

  useEffect(() => {
    void loadTracked();
  }, [loadTracked]);

  async function handleLookup(event: React.FormEvent) {
    event.preventDefault();
    const id = Number.parseInt(lookupInput.trim(), 10);
    if (!Number.isFinite(id) || id <= 0) return;
    setError(null);
    try {
      const found = await fetchTicketById(id, onSlowChange);
      onTicketTracked(found.id);
      setTickets((prev) =>
        prev.some((x) => x.id === found.id) ? prev : [found, ...prev]
      );
      setLookupInput("");
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setError(`${t.ticketId} #${id}: ${t.notFound}`);
      } else {
        setError(t.backendError);
      }
    }
  }

  return (
    <section className="stack">
      <div className="card stack-sm">
        <div className="row-between">
          <h2 className="card-title">{t.myTicketsTitle}</h2>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => void loadTracked()}
            disabled={loading}
          >
            {loading ? t.loading : t.refreshBtn}
          </button>
        </div>

        <form className="lookup-row" onSubmit={handleLookup}>
          <input
            type="number"
            min="1"
            className="input"
            placeholder={t.lookupPlaceholder}
            value={lookupInput}
            onChange={(e) => setLookupInput(e.target.value)}
          />
          <button type="submit" className="btn btn-primary btn-sm">
            {t.lookupBtn}
          </button>
        </form>

        {error && <div className="banner banner-error">{error}</div>}
      </div>

      {tickets.length === 0 && !loading ? (
        <div className="card muted">{t.myTicketsEmpty}</div>
      ) : (
        tickets.map((ticket) => (
          <article key={ticket.id} className="card stack-sm">
            <div className="row-between">
              <strong>
                {t.ticketId} #{ticket.id}
              </strong>
              <span className={`badge status-${ticket.status}`}>
                {t.statusLabels[ticket.status] || ticket.status}
              </span>
            </div>
            <p className="ticket-text">{ticket.transcript}</p>
            <div className="badge-row">
              <span className="badge badge-neutral">
                {t.categoryLabels[ticket.category] || ticket.category}
              </span>
              <span className={`badge priority-${ticket.priority}`}>
                {t.priorityLabels[ticket.priority] || ticket.priority}
              </span>
              {ticket.reporter_count > 1 && (
                <span className="badge badge-info">
                  {t.reporters}: {ticket.reporter_count}
                </span>
              )}
              {ticket.possible_duplicate_of && (
                <span className="badge badge-warn">
                  {t.possibleDupOf} #{ticket.possible_duplicate_of}
                </span>
              )}
            </div>
            <p className="muted small">
              {formatLocation(ticket, t)} ·{" "}
              {new Date(ticket.updated_at).toLocaleString()}
            </p>
          </article>
        ))
      )}
    </section>
  );
}
