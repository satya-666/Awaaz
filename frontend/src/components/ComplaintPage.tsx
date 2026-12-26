import { useEffect, useRef, useState } from "react";
import { ApiError, submitTextTicket, transcribeAudio } from "../api";
import type { Copy } from "../i18n";
import type { Ticket, TicketSubmitResponse } from "../types";

interface ComplaintPageProps {
  t: Copy;
  onSlowChange: (slow: boolean) => void;
  onTicketTracked: (id: number) => void;
}

const MAX_RECORD_SECONDS = 60;

function pickRecorderMimeType(): string | undefined {
  if (typeof MediaRecorder === "undefined") return undefined;
  const candidates = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg"];
  return candidates.find((m) => MediaRecorder.isTypeSupported(m));
}

function formatLocation(ticket: Ticket, t: Copy): string {
  const parts: string[] = [];
  if (ticket.building) parts.push(ticket.building);
  if (ticket.floor) parts.push(`${t.floorPrefix} ${ticket.floor}`);
  if (ticket.room) parts.push(`${t.roomPrefix} ${ticket.room}`);
  return parts.length ? parts.join(" · ") : t.notSpecified;
}

export default function ComplaintPage({
  t,
  onSlowChange,
  onTicketTracked,
}: ComplaintPageProps) {
  const recordingSupported =
    typeof window !== "undefined" &&
    typeof MediaRecorder !== "undefined" &&
    Boolean(navigator.mediaDevices?.getUserMedia);

  const [isRecording, setIsRecording] = useState(false);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [audioName, setAudioName] = useState("recording.webm");
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [transcript, setTranscript] = useState("");
  const [detectedLang, setDetectedLang] = useState("unknown");
  const [transcribing, setTranscribing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<TicketSubmitResponse | null>(null);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (audioUrl) URL.revokeObjectURL(audioUrl);
      if (timerRef.current) window.clearInterval(timerRef.current);
      streamRef.current?.getTracks().forEach((track) => track.stop());
    };
  }, [audioUrl]);

  function setPreview(blob: Blob, filename: string) {
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    setAudioBlob(blob);
    setAudioName(filename);
    setAudioUrl(URL.createObjectURL(blob));
  }

  function clearAudio() {
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    setAudioBlob(null);
    setAudioUrl(null);
    setElapsedSec(0);
    setError(null);
  }

  function stopRecording() {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setIsRecording(false);
  }

  async function startRecording() {
    setError(null);
    setResult(null);
    if (!recordingSupported) {
      setError(t.unsupportedRec);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];
      const mimeType = pickRecorderMimeType();
      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);
      recorderRef.current = recorder;

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onstop = () => {
        const finalType = recorder.mimeType || "audio/webm";
        const ext = finalType.includes("mp4")
          ? "mp4"
          : finalType.includes("ogg")
            ? "ogg"
            : "webm";
        const blob = new Blob(chunksRef.current, { type: finalType });
        setPreview(blob, `voice-note.${ext}`);
      };

      recorder.start();
      setIsRecording(true);
      setElapsedSec(0);
      timerRef.current = window.setInterval(() => {
        setElapsedSec((prev) => {
          if (prev + 1 >= MAX_RECORD_SECONDS) {
            stopRecording();
            return MAX_RECORD_SECONDS;
          }
          return prev + 1;
        });
      }, 1000);
    } catch {
      setError(t.micDenied);
      setIsRecording(false);
    }
  }

  function handleFileUpload(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setError(null);
    setResult(null);
    setPreview(file, file.name);
  }

  async function handleTranscribe() {
    if (!audioBlob) return;
    setError(null);
    setTranscribing(true);
    try {
      const res = await transcribeAudio(audioBlob, audioName, onSlowChange);
      if (!res.transcript.trim() || res.duration <= 0) {
        setError(t.silentAudio);
        return;
      }
      setTranscript(res.transcript);
      setDetectedLang(res.language || "unknown");
    } catch (err) {
      if (err instanceof ApiError && err.status === 0) {
        setError(t.backendError);
      } else {
        setError(err instanceof Error ? err.message : t.backendError);
      }
    } finally {
      setTranscribing(false);
    }
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const cleaned = transcript.trim();
    if (!cleaned) {
      setError(t.emptyTextError);
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const res = await submitTextTicket(cleaned, detectedLang, onSlowChange);
      setResult(res);
      if (res.ticket) {
        onTicketTracked(res.ticket.id);
      }
      if (res.action !== "needs_clarification") {
        setTranscript("");
        clearAudio();
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 0) {
        setError(t.backendError);
      } else {
        setError(err instanceof Error ? err.message : t.backendError);
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="stack">
      <div className="card">
        <p className="muted small">{t.privacyNote}</p>

        {!recordingSupported && (
          <div className="banner banner-warn">{t.unsupportedRec}</div>
        )}

        <div className="recorder-box">
          <button
            type="button"
            className={`btn btn-record ${isRecording ? "recording" : ""}`}
            onClick={isRecording ? stopRecording : startRecording}
            disabled={!recordingSupported || transcribing || submitting}
          >
            <span className="record-dot" aria-hidden="true" />
            {isRecording
              ? `${t.recordStop} (${elapsedSec}s / ${MAX_RECORD_SECONDS}s)`
              : `${t.recordStart} (${t.maxDuration})`}
          </button>

          <label className="upload-link">
            <span>{t.orUpload}</span>
            <input
              type="file"
              accept="audio/*"
              onChange={handleFileUpload}
              disabled={isRecording || transcribing}
            />
          </label>
        </div>

        {audioUrl && (
          <div className="audio-preview">
            <audio controls src={audioUrl} className="audio-el" />
            <div className="row-actions">
              <button
                type="button"
                className="btn btn-primary"
                onClick={handleTranscribe}
                disabled={transcribing || submitting}
              >
                {transcribing ? t.transcribing : t.transcribeBtn}
              </button>
              <button
                type="button"
                className="btn btn-ghost"
                onClick={clearAudio}
                disabled={transcribing}
              >
                {t.resetAudio}
              </button>
            </div>
          </div>
        )}
      </div>

      <form className="card stack" onSubmit={handleSubmit}>
        <label htmlFor="transcript-input" className="field-label">
          {t.transcriptLabel}
        </label>
        <textarea
          id="transcript-input"
          className="textarea"
          rows={4}
          placeholder={t.transcriptPlaceholder}
          value={transcript}
          onChange={(e) => setTranscript(e.target.value)}
        />

        {error && <div className="banner banner-error">{error}</div>}

        <button
          type="submit"
          className="btn btn-primary btn-block"
          disabled={submitting || transcribing}
        >
          {submitting ? t.submitting : t.submitBtn}
        </button>
      </form>

      {result && (
        <div
          className={`card result-card ${
            result.action === "merged"
              ? "result-merged"
              : result.action === "needs_clarification"
                ? "result-clarify"
                : "result-created"
          }`}
        >
          <h2 className="card-title">
            {result.action === "merged"
              ? t.resultMerged
              : result.action === "created_possible_duplicate"
                ? t.resultFlagged
                : result.action === "needs_clarification"
                  ? t.resultClarify
                  : t.resultCreated}
          </h2>

          {result.action === "needs_clarification" ? (
            <div className="stack-sm">
              <p>{result.question}</p>
              <p className="muted small">{t.clarifyHint}</p>
              {result.category_confidence !== null && (
                <p className="muted small">
                  {t.confidence}: {Math.round(result.category_confidence * 100)}%
                </p>
              )}
            </div>
          ) : (
            result.ticket && (
              <div className="stack-sm">
                {result.action === "merged" && (
                  <p className="highlight-text">
                    {t.mergedHint}{" "}
                    {result.similarity !== null && (
                      <span>
                        ({t.similarity}: {result.similarity.toFixed(2)})
                      </span>
                    )}
                  </p>
                )}
                {result.action === "created_possible_duplicate" &&
                  result.ticket.possible_duplicate_of && (
                    <p className="highlight-text">
                      {t.possibleDupOf} #{result.ticket.possible_duplicate_of}
                      {result.similarity !== null
                        ? ` (${t.similarity}: ${result.similarity.toFixed(2)})`
                        : ""}
                    </p>
                  )}
                <div className="meta-grid">
                  <div>
                    <span className="meta-label">{t.ticketId}</span>
                    <strong>#{result.ticket.id}</strong>
                  </div>
                  <div>
                    <span className="meta-label">{t.category}</span>
                    <strong>
                      {t.categoryLabels[result.ticket.category] ||
                        result.ticket.category}
                    </strong>
                  </div>
                  <div>
                    <span className="meta-label">{t.priority}</span>
                    <span className={`badge priority-${result.ticket.priority}`}>
                      {t.priorityLabels[result.ticket.priority] ||
                        result.ticket.priority}
                    </span>
                  </div>
                  <div>
                    <span className="meta-label">{t.location}</span>
                    <strong>{formatLocation(result.ticket, t)}</strong>
                  </div>
                  <div>
                    <span className="meta-label">{t.status}</span>
                    <span className={`badge status-${result.ticket.status}`}>
                      {t.statusLabels[result.ticket.status] || result.ticket.status}
                    </span>
                  </div>
                  <div>
                    <span className="meta-label">{t.reporters}</span>
                    <strong>{result.ticket.reporter_count}</strong>
                  </div>
                </div>
              </div>
            )
          )}
        </div>
      )}
    </section>
  );
}
