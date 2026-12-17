import { useEffect, useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { getAuth } from "./api";
import Navbar from "./components/Navbar";
import AuthPage from "./pages/AuthPage";
import CompanyDetailPage from "./pages/CompanyDetailPage";
import ContributePage from "./pages/ContributePage";
import ExplorePage from "./pages/ExplorePage";
import MyContributionsPage from "./pages/MyContributionsPage";
import PreparePage from "./pages/PreparePage";

export default function App() {
  const [user, setUser] = useState(() => getAuth().user);
  const [dark, setDark] = useState(() => localStorage.getItem("pdna_theme") !== "light");

  useEffect(() => {
    const root = document.documentElement;
    if (dark) {
      root.classList.add("dark");
      localStorage.setItem("pdna_theme", "dark");
    } else {
      root.classList.remove("dark");
      localStorage.setItem("pdna_theme", "light");
    }
  }, [dark]);

  return (
    <BrowserRouter>
      <div className="min-h-screen bg-[#faf9f6] text-zinc-900 dark:bg-[#111113] dark:text-zinc-100">
        <Navbar user={user} onAuthChange={setUser} dark={dark} onToggleDark={() => setDark(!dark)} />
        <Routes>
          <Route path="/" element={<ExplorePage user={user} />} />
          <Route path="/companies/:id" element={<CompanyDetailPage />} />
          <Route path="/contribute" element={<ContributePage user={user} onAuthChange={setUser} />} />
          <Route path="/my-contributions" element={<MyContributionsPage user={user} />} />
          <Route path="/prepare" element={<PreparePage user={user} />} />
          <Route path="/auth" element={<AuthPage onAuthChange={setUser} />} />
        </Routes>
      </div>
    </BrowserRouter>
  );
}
