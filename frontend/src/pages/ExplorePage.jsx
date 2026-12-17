import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Search } from "lucide-react";
import { apiFetch } from "../api";

export default function ExplorePage({ user }) {
  const [companies, setCompanies] = useState([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadCompanies() {
    setLoading(true);
    setError("");
    try {
      const data = await apiFetch("/companies");
      setCompanies(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadCompanies();
  }, []);

  const filtered = companies.filter((c) =>
    c.name.toLowerCase().includes(query.trim().toLowerCase())
  );

  return (
    <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <div className="flex flex-col gap-4 border-b border-zinc-200 pb-6 dark:border-zinc-800 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-3xl text-zinc-900 dark:text-zinc-100">Company Interview Archive</h1>
          <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
            Browse verified round breakdowns and topic frequencies contributed by seniors.
          </p>
        </div>
        <Link
          to={user?.can_contribute ? "/contribute" : "/prepare"}
          className="inline-flex items-center justify-center rounded-md bg-[#2e7d4b] px-4 py-2 text-sm font-medium text-white hover:bg-[#25683d]"
        >
          {user?.can_contribute ? "Share an Experience" : "Build Preparation Plan"}
        </Link>
      </div>

      <div className="relative mt-6">
        <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Filter companies by name..."
          className="w-full rounded-md border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-[#2e7d4b] focus:outline-none dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:placeholder:text-zinc-500"
        />
      </div>

      {loading && (
        <div className="mt-6 space-y-2">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-14 animate-pulse rounded-md border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900" />
          ))}
        </div>
      )}

      {!loading && error && (
        <div className="mt-6 rounded-md border border-red-200 bg-red-50 p-4 text-sm text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          <p>{error}</p>
          <button onClick={loadCompanies} className="mt-2 font-medium underline">
            Retry
          </button>
        </div>
      )}

      {!loading && !error && filtered.length === 0 && (
        <div className="mt-6 rounded-md border border-zinc-200 bg-white p-6 text-sm text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300">
          <p className="font-medium text-zinc-900 dark:text-zinc-100">No published company reports match your search.</p>
          <p className="mt-1 text-zinc-600 dark:text-zinc-400">
            Seniors can add the first experience report to populate company intelligence.
          </p>
          <Link to="/contribute" className="mt-3 inline-block text-sm font-medium text-[#2e7d4b] underline dark:text-emerald-400">
            Contribute a report
          </Link>
        </div>
      )}

      {!loading && !error && filtered.length > 0 && (
        <ul className="mt-6 divide-y divide-zinc-200 rounded-md border border-zinc-200 bg-white dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-900">
          {filtered.map((company) => (
            <li key={company.id}>
              <Link
                to={`/companies/${company.id}`}
                className="flex items-center justify-between px-4 py-3.5 hover:bg-zinc-50 dark:hover:bg-zinc-800/60"
              >
                <span className="font-medium text-zinc-900 dark:text-zinc-100">{company.name}</span>
                <span className="font-mono-meta text-xs text-zinc-600 dark:text-zinc-400">
                  {company.report_count} {company.report_count === 1 ? "report" : "reports"}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
