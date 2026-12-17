import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { apiFetch } from "../api";

export default function PreparePage({ user }) {
  const [searchParams] = useSearchParams();
  const [companies, setCompanies] = useState([]);
  const [companyId, setCompanyId] = useState(searchParams.get("companyId") || "");
  const [targetRole, setTargetRole] = useState("SDE");
  const [interviewDate, setInterviewDate] = useState("2026-02-15");
  const [dailyHours, setDailyHours] = useState(2);
  const [weakTopics, setWeakTopics] = useState("SQL, Dynamic Programming");

  const [plan, setPlan] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch("/companies")
      .then((list) => {
        setCompanies(list);
        if (!companyId && list.length > 0) {
          setCompanyId(String(list[0].id));
        }
      })
      .catch(() => {});
  }, []);

  if (!user) {
    return (
      <main className="mx-auto max-w-2xl px-4 py-10">
        <div className="rounded-md border border-zinc-200 bg-white p-6 text-sm text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300">
          <p className="font-medium text-zinc-900 dark:text-zinc-100">Sign in to build and track your preparation plan.</p>
          <Link to="/auth" className="mt-3 inline-block text-sm font-medium text-[#2e7d4b] underline dark:text-emerald-400">
            Go to sign in
          </Link>
        </div>
      </main>
    );
  }

  async function handleGenerate(e) {
    e.preventDefault();
    if (!companyId) {
      setError("Select a company first.");
      return;
    }
    setError("");
    setLoading(true);
    try {
      const topics = weakTopics
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);
      const data = await apiFetch("/plans", {
        method: "POST",
        body: JSON.stringify({
          company_id: Number(companyId),
          target_role: targetRole,
          interview_date: interviewDate,
          daily_hours: Number(dailyHours),
          weak_topics: topics,
        }),
      });
      setPlan(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function toggleTask(task) {
    if (!plan) return;
    try {
      const updated = await apiFetch(`/plans/${plan.id}/tasks/${task.id}`, {
        method: "PATCH",
        body: JSON.stringify({ completed: !task.completed }),
      });
      setPlan(updated);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
      <h1 className="text-3xl text-zinc-900 dark:text-zinc-100">Preparation Plan</h1>
      <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
        Generate a daily checklist grounded in contributed senior reports and your weak topics.
      </p>

      <form onSubmit={handleGenerate} className="mt-6 grid gap-4 rounded-md border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900 sm:grid-cols-2">
        <div>
          <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300">Company</label>
          <select
            value={companyId}
            onChange={(e) => setCompanyId(e.target.value)}
            className="mt-1 w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
          >
            {companies.length === 0 && <option value="">No companies yet</option>}
            {companies.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.report_count})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300">Target role</label>
          <input
            type="text"
            required
            value={targetRole}
            onChange={(e) => setTargetRole(e.target.value)}
            className="mt-1 w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300">Interview date</label>
          <input
            type="date"
            required
            value={interviewDate}
            onChange={(e) => setInterviewDate(e.target.value)}
            className="mt-1 w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300">Daily study hours</label>
          <input
            type="number"
            min={0.5}
            max={12}
            step={0.5}
            required
            value={dailyHours}
            onChange={(e) => setDailyHours(e.target.value)}
            className="mt-1 w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
          />
        </div>

        <div className="sm:col-span-2">
          <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300">Weak topics (comma-separated)</label>
          <input
            type="text"
            value={weakTopics}
            onChange={(e) => setWeakTopics(e.target.value)}
            className="mt-1 w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
          />
        </div>

        {error && (
          <div className="sm:col-span-2 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
            {error}
          </div>
        )}

        <div className="sm:col-span-2">
          <button
            type="submit"
            disabled={loading}
            className="rounded-md bg-[#2e7d4b] px-5 py-2 text-sm font-medium text-white hover:bg-[#25683d] disabled:opacity-60"
          >
            {loading ? "Generating plan..." : "Generate Checklist"}
          </button>
        </div>
      </form>

      {plan && (
        <section className="mt-8 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-200 pb-3 dark:border-zinc-800">
            <h2 className="text-2xl text-zinc-900 dark:text-zinc-100">Your Daily Checklist</h2>
            <span className="font-mono-meta text-xs text-zinc-600 dark:text-zinc-400">
              {plan.is_generic_fallback
                ? "Generic fallback (limited company data)"
                : `Cited from ${plan.sample_size} contributed reports`}
            </span>
          </div>

          {plan.needs_refresh && (
            <div className="rounded-md border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-300">
              One or more cited senior reports were updated or withdrawn. Regenerate this plan to refresh citations.
            </div>
          )}

          {plan.notes && <p className="text-sm text-zinc-600 dark:text-zinc-400">{plan.notes}</p>}

          <ul className="divide-y divide-zinc-200 rounded-md border border-zinc-200 bg-white dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-900">
            {plan.tasks.map((task) => (
              <li key={task.id} className="flex items-start gap-3 p-4">
                <input
                  type="checkbox"
                  checked={task.completed}
                  onChange={() => toggleTask(task)}
                  className="mt-1 h-4 w-4 accent-[#2e7d4b]"
                />
                <div className="flex-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className={`text-sm font-medium ${task.completed ? "line-through text-zinc-400 dark:text-zinc-500" : "text-zinc-900 dark:text-zinc-100"}`}>
                      Day {task.day_index} · {task.topic}
                    </span>
                    <span className="font-mono-meta text-xs text-zinc-500 dark:text-zinc-400">
                      {task.duration_mins} min
                    </span>
                  </div>
                  <p className={`mt-1 text-sm ${task.completed ? "line-through text-zinc-400 dark:text-zinc-500" : "text-zinc-700 dark:text-zinc-300"}`}>
                    {task.task_text}
                  </p>
                  {task.cited_experience_ids.length > 0 && (
                    <p className="font-mono-meta mt-1 text-xs text-zinc-500 dark:text-zinc-400">
                      Sources: #{task.cited_experience_ids.join(", #")}
                    </p>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}
