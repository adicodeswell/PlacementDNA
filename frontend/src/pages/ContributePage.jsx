import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Mic, Square } from "lucide-react";
import { getAuth, apiFetch, saveAuth } from "../api";

const QUESTIONS = [
  {
    id: "q1_company_role",
    label: "1. Which company, role, hiring type, and approximate cycle?",
    placeholder: "e.g., TCS, SDE Intern, on-campus, 2025-2026 cycle",
  },
  {
    id: "q2_rounds",
    label: "2. What were the selection rounds?",
    placeholder: "e.g., Round 1: Online Assessment (2 DSA), Round 2: Technical Interview",
  },
  {
    id: "q3_topics",
    label: "3. Which broad topics or skills were tested?",
    placeholder: "e.g., Arrays, SQL joins, OS scheduling, OOP concepts",
  },
  {
    id: "q4_resources",
    label: "4. What resources helped, and what would you do differently?",
    placeholder: "e.g., Striver A2Z sheet and SQLBolt; would practice more timed mocks",
  },
  {
    id: "q5_other",
    label: "5. Any other advice? (Optional)",
    placeholder: "Any final tips for juniors preparing for this company",
  },
];

export default function ContributePage({ user, onAuthChange }) {
  const navigate = useNavigate();
  const [answers, setAnswers] = useState({
    q1_company_role: "",
    q2_rounds: "",
    q3_topics: "",
    q4_resources: "",
    q5_other: "",
  });
  const [consent, setConsent] = useState(false);
  const [recordingId, setRecordingId] = useState(null);
  const [transcribingId, setTranscribingId] = useState(null);
  const [audioUrls, setAudioUrls] = useState({});
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);

  const [draftResult, setDraftResult] = useState(null);
  const [followUpText, setFollowUpText] = useState("");
  const [previewSummary, setPreviewSummary] = useState("");
  const [previewAdvice, setPreviewAdvice] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [publishedExp, setPublishedExp] = useState(null);

  if (!user) {
    return (
      <main className="mx-auto max-w-2xl px-4 py-10">
        <div className="rounded-md border border-zinc-200 bg-white p-6 text-sm text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300">
          <p className="font-medium text-zinc-900 dark:text-zinc-100">Sign in to contribute an interview experience.</p>
          <Link to="/auth" className="mt-3 inline-block text-sm font-medium text-[#2e7d4b] underline dark:text-emerald-400">
            Go to sign in
          </Link>
        </div>
      </main>
    );
  }

  async function handleUnlockContributor() {
    setError("");
    setSubmitting(true);
    try {
      const updatedUser = await apiFetch("/auth/unlock-contributor", { method: "POST" });
      const { token } = getAuth();
      if (token) saveAuth(token, updatedUser);
      if (onAuthChange) onAuthChange(updatedUser);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  if (!user.can_contribute) {
    return (
      <main className="mx-auto max-w-2xl px-4 py-10">
        <div className="rounded-md border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900">
          <h1 className="text-2xl text-zinc-900 dark:text-zinc-100">Unlock Contributor Access</h1>
          <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
            Participants (juniors) can contribute interview experiences once they have attended a job or internship interview.
          </p>
          {error && (
            <p className="mt-3 rounded-md border border-red-200 bg-red-50 p-2.5 text-xs text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
              {error}
            </p>
          )}
          <div className="mt-5 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={handleUnlockContributor}
              disabled={submitting}
              className="rounded-md bg-[#2e7d4b] px-4 py-2 text-sm font-medium text-white hover:bg-[#25683d] disabled:opacity-60"
            >
              {submitting ? "Unlocking..." : "I've Attended an Interview — Unlock Access"}
            </button>
            <Link
              to="/prepare"
              className="rounded-md border border-zinc-300 px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
            >
              Back to My Preparation
            </Link>
          </div>
        </div>
      </main>
    );
  }

  async function toggleRecording(questionId) {
    setError("");
    if (recordingId === questionId) {
      recorderRef.current?.stop();
      setRecordingId(null);
      return;
    }

    if (!consent) {
      setError("Please check the consent box before recording audio.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];

      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        const url = URL.createObjectURL(blob);
        setAudioUrls((prev) => ({ ...prev, [questionId]: url }));

        setTranscribingId(questionId);
        try {
          const form = new FormData();
          form.append("consent_given", "true");
          form.append("audio", blob, `${questionId}.webm`);
          const res = await apiFetch("/experiences/transcribe", { method: "POST", body: form });
          setAnswers((prev) => ({
            ...prev,
            [questionId]: prev[questionId] ? `${prev[questionId]} ${res.transcript}` : res.transcript,
          }));
        } catch (err) {
          setError(err.message);
        } finally {
          setTranscribingId(null);
        }
      };

      recorderRef.current = recorder;
      recorder.start();
      setRecordingId(questionId);
    } catch {
      setError("Microphone access denied or unavailable.");
    }
  }

  async function handleExtract(e) {
    e.preventDefault();
    setError("");
    if (!consent) {
      setError("Please confirm consent before submitting.");
      return;
    }

    const filled = QUESTIONS.filter((q) => answers[q.id].trim()).map((q) => ({
      question_id: q.id,
      text: answers[q.id].trim(),
    }));
    if (filled.length === 0) {
      setError("Please answer at least one question.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await apiFetch("/experiences/draft", {
        method: "POST",
        body: JSON.stringify({
          draft_id: draftResult?.draft_id || null,
          consent_given: consent,
          answers: filled,
          follow_up_answers: followUpText.trim() ? [followUpText.trim()] : [],
        }),
      });
      setDraftResult(res);
      setFollowUpText("");
      setPreviewSummary(res.draft.public_summary || "");
      setPreviewAdvice(res.draft.advice || "");
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handlePublish() {
    if (!draftResult) return;
    setError("");
    setSubmitting(true);
    try {
      const updatedDraft = {
        ...draftResult.draft,
        public_summary: previewSummary,
        advice: previewAdvice || null,
      };
      const exp = await apiFetch("/experiences/publish", {
        method: "POST",
        body: JSON.stringify({
          idempotency_key: `pub-${draftResult.draft_id}`,
          consent_given: consent,
          draft: updatedDraft,
        }),
      });
      setPublishedExp(exp);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  if (publishedExp) {
    return (
      <main className="mx-auto max-w-2xl px-4 py-10">
        <div className="rounded-md border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900">
          <h1 className="text-2xl text-zinc-900 dark:text-zinc-100">Experience Published</h1>
          <p className="mt-2 text-sm text-zinc-700 dark:text-zinc-300">
            Your report for <span className="font-semibold">{publishedExp.company}</span> ({publishedExp.role}) is now live for juniors.
          </p>
          <div className="mt-5 flex gap-3">
            <button
              onClick={() => navigate("/")}
              className="rounded-md bg-[#2e7d4b] px-4 py-2 text-sm font-medium text-white hover:bg-[#25683d]"
            >
              Browse Archive
            </button>
            <button
              onClick={() => {
                setPublishedExp(null);
                setDraftResult(null);
                setAnswers({ q1_company_role: "", q2_rounds: "", q3_topics: "", q4_resources: "", q5_other: "" });
              }}
              className="rounded-md border border-zinc-300 px-4 py-2 text-sm text-zinc-700 dark:border-zinc-700 dark:text-zinc-300"
            >
              Add Another
            </button>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-2xl px-4 py-8 sm:px-6">
      <h1 className="text-3xl text-zinc-900 dark:text-zinc-100">Share Interview Experience</h1>
      <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
        Type your answers or record voice notes per question. You will review and confirm the structured summary before anything is published.
      </p>

      <label className="mt-5 flex items-start gap-2.5 rounded-md border border-zinc-200 bg-white p-3.5 text-xs text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300">
        <input
          type="checkbox"
          checked={consent}
          onChange={(e) => setConsent(e.target.checked)}
          className="mt-0.5 accent-[#2e7d4b]"
        />
        <span>
          I consent to sharing an anonymized summary of this experience with college juniors and understand temporary audio is deleted right after transcription.
        </span>
      </label>

      <form onSubmit={handleExtract} className="mt-6 space-y-5">
        {QUESTIONS.map((q) => (
          <div key={q.id} className="space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <label className="text-sm font-medium text-zinc-900 dark:text-zinc-100">{q.label}</label>
              <button
                type="button"
                onClick={() => toggleRecording(q.id)}
                disabled={transcribingId === q.id}
                className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium ${
                  recordingId === q.id
                    ? "border-red-300 bg-red-50 text-red-700 dark:border-red-800 dark:bg-red-950/50 dark:text-red-300"
                    : "border-zinc-300 bg-white text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
                }`}
              >
                {recordingId === q.id ? <Square className="h-3 w-3" /> : <Mic className="h-3 w-3" />}
                {recordingId === q.id
                  ? "Stop"
                  : transcribingId === q.id
                  ? "Transcribing..."
                  : "Record"}
              </button>
            </div>

            <textarea
              rows={2}
              value={answers[q.id]}
              onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
              placeholder={q.placeholder}
              className="w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-[#2e7d4b] focus:outline-none dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:placeholder:text-zinc-500"
            />

            {audioUrls[q.id] && <audio controls src={audioUrls[q.id]} className="h-8 w-full" />}
          </div>
        ))}

        {draftResult?.status === "needs_follow_up" && (
          <div className="rounded-md border border-amber-300 bg-amber-50 p-4 text-sm dark:border-amber-800 dark:bg-amber-950/40">
            <p className="font-medium text-amber-950 dark:text-amber-200">A few details are missing:</p>
            <ul className="mt-1.5 list-disc pl-5 text-amber-900 dark:text-amber-300">
              {draftResult.follow_up_questions.map((fq, i) => (
                <li key={i}>{fq}</li>
              ))}
            </ul>
            <textarea
              rows={2}
              value={followUpText}
              onChange={(e) => setFollowUpText(e.target.value)}
              placeholder="Reply to the follow-up questions here..."
              className="mt-3 w-full rounded-md border border-amber-300 bg-white px-3 py-2 text-sm dark:border-amber-800 dark:bg-zinc-950 dark:text-zinc-100"
            />
          </div>
        )}

        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="rounded-md bg-[#2e7d4b] px-5 py-2 text-sm font-medium text-white hover:bg-[#25683d] disabled:opacity-60"
        >
          {submitting
            ? "Processing..."
            : draftResult?.status === "needs_follow_up"
            ? "Submit Follow-up"
            : "Generate Structured Preview"}
        </button>
      </form>

      {draftResult && draftResult.status !== "needs_follow_up" && (
        <section className="mt-8 rounded-md border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
          <div className="flex items-center justify-between border-b border-zinc-100 pb-3 dark:border-zinc-800">
            <h2 className="text-xl text-zinc-900 dark:text-zinc-100">Review Before Publishing</h2>
            <span className="font-mono-meta text-xs text-zinc-600 dark:text-zinc-400">
              Status: {draftResult.status}
            </span>
          </div>

          {draftResult.quality?.flags?.length > 0 && (
            <div className="mt-3 rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-300">
              {draftResult.quality.flags.map((f, i) => (
                <p key={i}>{f}</p>
              ))}
            </div>
          )}

          <div className="mt-4 space-y-3 text-sm">
            <div className="font-mono-meta text-xs text-zinc-600 dark:text-zinc-400">
              {draftResult.draft.company || "Unknown"} · {draftResult.draft.role || "Unknown"} ·{" "}
              {draftResult.draft.hiring_type || "unknown"} · {draftResult.draft.cycle || "unknown"}
            </div>

            <div>
              <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300">Public summary</label>
              <textarea
                rows={3}
                value={previewSummary}
                onChange={(e) => setPreviewSummary(e.target.value)}
                className="mt-1 w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300">Advice</label>
              <textarea
                rows={2}
                value={previewAdvice}
                onChange={(e) => setPreviewAdvice(e.target.value)}
                className="mt-1 w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
              />
            </div>

            <button
              type="button"
              onClick={handlePublish}
              disabled={submitting}
              className="rounded-md bg-[#2e7d4b] px-5 py-2 text-sm font-medium text-white hover:bg-[#25683d]"
            >
              Confirm & Publish
            </button>
          </div>
        </section>
      )}
    </main>
  );
}
