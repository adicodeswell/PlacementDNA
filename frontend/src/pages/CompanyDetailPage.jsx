import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiFetch } from "../api";

export default function CompanyDetailPage() {
  const { id } = useParams();
  const [intel, setIntel] = useState(null);
  const [roleFilter, setRoleFilter] = useState("");
  const [cycleFilter, setCycleFilter] = useState("");
  const [openExcerpts, setOpenExcerpts] = useState({});
  const [flaggingId, setFlaggingId] = useState(null);
  const [flagReason, setFlagReason] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadIntelligence() {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams();
      if (roleFilter) params.set("role", roleFilter);
      if (cycleFilter) params.set("cycle", cycleFilter);
      const qs = params.toString() ? `?${params.toString()}` : "";
      const data = await apiFetch(`/companies/${id}/intelligence${qs}`);
      setIntel(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadIntelligence();
  }, [id, roleFilter, cycleFilter]);

  function toggleExcerpt(expId) {
    setOpenExcerpts((prev) => ({ ...prev, [expId]: !prev[expId] }));
  }

  async function submitFlag(expId) {
    if (!flagReason.trim()) return;
    try {
      await apiFetch(`/experiences/${expId}/flag`, {
        method: "POST",
        body: JSON.stringify({ reason: flagReason.trim() }),
      });
      setFlaggingId(null);
      setFlagReason("");
    } catch (err) {
      setError(err.message);
    }
  }

  if (loading) {
    return (
      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
        <div className="h-32 animate-pulse rounded-md border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900" />
      </main>
    );
  }

  if (error || !intel) {
    return (
      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
        <div className="rounded-md border border-red-200 bg-red-50 p-4 text-sm text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          {error || "Company not found"}
        </div>
      </main>
    );
  }

  const maxTopicCount = Math.max(1, ...intel.topic_frequencies.map((t) => t.count));

  return (
    <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <div className="flex flex-col gap-4 border-b border-zinc-200 pb-6 dark:border-zinc-800 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <Link to="/" className="text-xs font-medium text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100">
            ← All companies
          </Link>
          <h1 className="mt-1 text-3xl text-zinc-900 dark:text-zinc-100">{intel.company_name}</h1>
          <p className="font-mono-meta mt-1 text-xs text-zinc-600 dark:text-zinc-400">
            Sample size: {intel.sample_size} contributed {intel.sample_size === 1 ? "report" : "reports"} (historical counts, not predictions)
          </p>
        </div>
        <Link
          to={`/prepare?companyId=${intel.company_id}`}
          className="inline-flex items-center justify-center rounded-md bg-[#2e7d4b] px-4 py-2 text-sm font-medium text-white hover:bg-[#25683d]"
        >
          Build Preparation Plan
        </Link>
      </div>

      <div className="mt-5 flex flex-wrap gap-3">
        <select
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
          className="rounded-md border border-zinc-300 bg-white px-3 py-1.5 text-sm text-zinc-800 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
        >
          <option value="">All roles</option>
          {intel.roles.map((r) => (
            <option key={r} value={r}>{r}</option>
          ))}
        </select>

        <select
          value={cycleFilter}
          onChange={(e) => setCycleFilter(e.target.value)}
          className="rounded-md border border-zinc-300 bg-white px-3 py-1.5 text-sm text-zinc-800 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
        >
          <option value="">All cycles</option>
          {intel.cycles.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
      </div>

      {intel.topic_frequencies.length > 0 && (
        <section className="mt-6 rounded-md border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
          <h2 className="text-xl text-zinc-900 dark:text-zinc-100">Topic Frequencies</h2>
          <div className="mt-3 space-y-2.5">
            {intel.topic_frequencies.map((tf) => (
              <div key={tf.topic} className="flex items-center gap-3 text-sm">
                <span className="w-40 shrink-0 text-zinc-800 dark:text-zinc-200">{tf.topic}</span>
                <div className="h-2.5 flex-1 rounded-sm bg-zinc-100 dark:bg-zinc-800">
                  <div
                    className="h-2.5 rounded-sm bg-[#2e7d4b]"
                    style={{ width: `${(tf.count / maxTopicCount) * 100}%` }}
                  />
                </div>
                <span className="font-mono-meta w-12 text-right text-xs text-zinc-600 dark:text-zinc-400">
                  {tf.count}/{intel.sample_size}
                </span>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="mt-8 space-y-4">
        <h2 className="text-xl text-zinc-900 dark:text-zinc-100">Experience Reports</h2>
        {intel.experiences.map((exp) => (
          <article key={exp.id} className="rounded-md border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-100 pb-3 dark:border-zinc-800">
              <div>
                <span className="font-semibold text-zinc-900 dark:text-zinc-100">{exp.role}</span>
                <span className="mx-2 text-zinc-300 dark:text-zinc-700">•</span>
                <span className="font-mono-meta text-xs text-zinc-600 dark:text-zinc-400">
                  {exp.hiring_type} · {exp.cycle}
                </span>
              </div>
              <button
                onClick={() => setFlaggingId(flaggingId === exp.id ? null : exp.id)}
                className="text-xs text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100"
              >
                Flag report
              </button>
            </div>

            <p className="mt-3 text-sm leading-relaxed text-zinc-800 dark:text-zinc-200">{exp.public_summary}</p>

            {exp.rounds.length > 0 && (
              <div className="mt-4 space-y-2 border-l-2 border-zinc-200 pl-3 dark:border-zinc-700">
                {exp.rounds.map((r) => (
                  <div key={r.round_order} className="text-sm">
                    <span className="font-medium text-zinc-900 dark:text-zinc-100">
                      Round {r.round_order}: {r.round_type}
                    </span>
                    {r.topics.length > 0 && (
                      <span className="font-mono-meta ml-2 text-xs text-zinc-500 dark:text-zinc-400">
                        [{r.topics.join(", ")}]
                      </span>
                    )}
                    {r.notes && <p className="mt-0.5 text-zinc-600 dark:text-zinc-400">{r.notes}</p>}
                  </div>
                ))}
              </div>
            )}

            {exp.advice && (
              <p className="mt-3 text-sm text-zinc-700 dark:text-zinc-300">
                <span className="font-medium text-zinc-900 dark:text-zinc-100">Advice:</span> {exp.advice}
              </p>
            )}

            {exp.evidence_excerpts.length > 0 && (
              <div className="mt-3">
                <button
                  onClick={() => toggleExcerpt(exp.id)}
                  className="text-xs font-medium text-[#2e7d4b] hover:underline dark:text-emerald-400"
                >
                  {openExcerpts[exp.id] ? "Hide supporting excerpts" : "View supporting excerpts"}
                </button>
                {openExcerpts[exp.id] && (
                  <div className="mt-2 space-y-1.5 rounded-md bg-zinc-50 p-3 text-xs text-zinc-700 dark:bg-zinc-800/70 dark:text-zinc-300">
                    {exp.evidence_excerpts.map((ex, idx) => (
                      <p key={idx}>
                        <span className="font-mono-meta text-zinc-500 dark:text-zinc-400">[{ex.question_id}]</span> "{ex.quote}"
                      </p>
                    ))}
                  </div>
                )}
              </div>
            )}

            {flaggingId === exp.id && (
              <div className="mt-3 flex gap-2 border-t border-zinc-100 pt-3 dark:border-zinc-800">
                <input
                  type="text"
                  value={flagReason}
                  onChange={(e) => setFlagReason(e.target.value)}
                  placeholder="Describe inaccuracy or privacy concern..."
                  className="flex-1 rounded-md border border-zinc-300 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
                />
                <button
                  onClick={() => submitFlag(exp.id)}
                  className="rounded-md bg-zinc-900 px-3 py-1.5 text-xs font-medium text-white dark:bg-zinc-100 dark:text-zinc-900"
                >
                  Submit flag
                </button>
              </div>
            )}
          </article>
        ))}
      </section>
    </main>
  );
}
