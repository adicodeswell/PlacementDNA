import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch } from "../api";

export default function MyContributionsPage({ user }) {
  const [items, setItems] = useState([]);
  const [editingId, setEditingId] = useState(null);
  const [summary, setSummary] = useState("");
  const [advice, setAdvice] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadMine() {
    setLoading(true);
    setError("");
    try {
      const data = await apiFetch("/experiences/mine");
      setItems(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (user) loadMine();
  }, [user]);

  if (!user) {
    return (
      <main className="mx-auto max-w-2xl px-4 py-10">
        <div className="rounded-md border border-zinc-200 bg-white p-6 text-sm dark:border-zinc-800 dark:bg-zinc-900">
          <Link to="/auth" className="font-medium text-[#2e7d4b] underline dark:text-emerald-400">
            Sign in to view your contributions
          </Link>
        </div>
      </main>
    );
  }

  async function handleSave(expId) {
    try {
      const updated = await apiFetch(`/experiences/${expId}`, {
        method: "PATCH",
        body: JSON.stringify({ public_summary: summary, advice: advice || null }),
      });
      setItems((prev) => prev.map((it) => (it.id === expId ? updated : it)));
      setEditingId(null);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleWithdraw(expId) {
    try {
      await apiFetch(`/experiences/${expId}`, { method: "DELETE" });
      setItems((prev) =>
        prev.map((it) => (it.id === expId ? { ...it, status: "withdrawn" } : it))
      );
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
      <div className="flex items-end justify-between border-b border-zinc-200 pb-5 dark:border-zinc-800">
        <div>
          <h1 className="text-3xl text-zinc-900 dark:text-zinc-100">My Contributions</h1>
          <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
            Edit summaries or withdraw reports at any time. Withdrawn reports leave search immediately.
          </p>
        </div>
        <Link
          to="/contribute"
          className="rounded-md bg-[#2e7d4b] px-4 py-2 text-sm font-medium text-white hover:bg-[#25683d]"
        >
          New Report
        </Link>
      </div>

      {loading && (
        <div className="mt-6 h-24 animate-pulse rounded-md border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900" />
      )}

      {error && (
        <div className="mt-6 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          {error}
        </div>
      )}

      {!loading && items.length === 0 && (
        <div className="mt-6 rounded-md border border-zinc-200 bg-white p-6 text-sm text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300">
          You haven't published any interview reports yet.
        </div>
      )}

      <div className="mt-6 space-y-4">
        {items.map((exp) => (
          <article key={exp.id} className="rounded-md border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-100 pb-3 dark:border-zinc-800">
              <div>
                <span className="font-semibold text-zinc-900 dark:text-zinc-100">{exp.company}</span>
                <span className="mx-2 text-zinc-400">·</span>
                <span className="text-sm text-zinc-700 dark:text-zinc-300">{exp.role}</span>
              </div>
              <span className="font-mono-meta text-xs text-zinc-500 dark:text-zinc-400">
                {exp.status}
              </span>
            </div>

            {editingId === exp.id ? (
              <div className="mt-3 space-y-3 text-sm">
                <textarea
                  rows={3}
                  value={summary}
                  onChange={(e) => setSummary(e.target.value)}
                  className="w-full rounded-md border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
                />
                <textarea
                  rows={2}
                  value={advice}
                  onChange={(e) => setAdvice(e.target.value)}
                  placeholder="Advice (optional)"
                  className="w-full rounded-md border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
                />
                <div className="flex gap-2">
                  <button
                    onClick={() => handleSave(exp.id)}
                    className="rounded-md bg-[#2e7d4b] px-3.5 py-1.5 text-xs font-medium text-white"
                  >
                    Save
                  </button>
                  <button
                    onClick={() => setEditingId(null)}
                    className="rounded-md border border-zinc-300 px-3.5 py-1.5 text-xs dark:border-zinc-700"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <>
                <p className="mt-3 text-sm text-zinc-800 dark:text-zinc-200">{exp.public_summary}</p>
                {exp.advice && (
                  <p className="mt-2 text-xs text-zinc-600 dark:text-zinc-400">Advice: {exp.advice}</p>
                )}
                {exp.status === "published" && (
                  <div className="mt-4 flex gap-3 text-xs">
                    <button
                      onClick={() => {
                        setEditingId(exp.id);
                        setSummary(exp.public_summary);
                        setAdvice(exp.advice || "");
                      }}
                      className="font-medium text-[#2e7d4b] hover:underline dark:text-emerald-400"
                    >
                      Edit
                    </button>
                    <button
                      onClick={() => handleWithdraw(exp.id)}
                      className="text-red-600 hover:underline dark:text-red-400"
                    >
                      Withdraw
                    </button>
                  </div>
                )}
              </>
            )}
          </article>
        ))}
      </div>
    </main>
  );
}
