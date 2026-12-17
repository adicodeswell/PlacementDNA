import { Link, NavLink, useNavigate } from "react-router-dom";
import { Moon, Sun } from "lucide-react";
import { clearAuth } from "../api";

export default function Navbar({ user, onAuthChange, dark, onToggleDark }) {
  const navigate = useNavigate();

  function handleLogout() {
    clearAuth();
    onAuthChange(null);
    navigate("/auth");
  }

  const linkClass = ({ isActive }) =>
    isActive
      ? "text-zinc-900 dark:text-zinc-100 font-semibold border-b-2 border-[#2e7d4b] pb-1"
      : "text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 pb-1";

  const isContributor = Boolean(user?.can_contribute);

  return (
    <header className="border-b border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3.5 sm:px-6">
        <div className="flex items-center gap-8">
          <Link to="/" className="text-xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
            PlacementDNA
          </Link>
          <nav className="flex items-center gap-5 text-sm">
            {isContributor ? (
              <>
                <NavLink to="/contribute" className={linkClass}>
                  Contribute
                </NavLink>
                <NavLink to="/my-contributions" className={linkClass}>
                  My Contributions
                </NavLink>
                <NavLink to="/" end className={linkClass}>
                  Explore
                </NavLink>
                <NavLink to="/prepare" className={linkClass}>
                  Preparation
                </NavLink>
              </>
            ) : (
              <>
                <NavLink to="/" end className={linkClass}>
                  Explore
                </NavLink>
                <NavLink to="/prepare" className={linkClass}>
                  My Preparation
                </NavLink>
                <NavLink to="/contribute" className={linkClass}>
                  Share Interview
                </NavLink>
              </>
            )}
          </nav>
        </div>

        <div className="flex items-center gap-3 text-sm">
          <button
            type="button"
            onClick={onToggleDark}
            aria-label="Toggle theme"
            className="rounded-md border border-zinc-300 p-1.5 text-zinc-600 hover:bg-zinc-100 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
          >
            {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>

          {user ? (
            <>
              <span className="hidden text-zinc-600 dark:text-zinc-300 sm:inline">
                {user.name}{" "}
                <span className="font-mono-meta text-xs text-zinc-500 dark:text-zinc-400">
                  ({isContributor ? "Contributor" : "Participant"})
                </span>
              </span>
              <button
                onClick={handleLogout}
                className="rounded-md border border-zinc-300 px-3 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
              >
                Sign out
              </button>
            </>
          ) : (
            <Link
              to="/auth"
              className="rounded-md bg-[#2e7d4b] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#25683d]"
            >
              Sign in
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
