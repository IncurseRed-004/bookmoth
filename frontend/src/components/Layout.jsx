import { Link } from "react-router-dom";
import { Moon, Sun } from "lucide-react";
import MothLogo from "./MothLogo";
import { useTheme } from "../hooks/useTheme";

export default function Layout({ children }) {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen flex flex-col bg-[var(--bm-bg)] text-[var(--bm-ink)]">
      <header className="border-b border-[var(--bm-border)] bg-[var(--bm-bg)]/90 backdrop-blur sticky top-0 z-30">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <Link
            to="/"
            className="hover:opacity-85 transition-opacity focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--bm-accent)] rounded-lg"
            aria-label="Bookmoth Home"
          >
            <MothLogo size={32} />
          </Link>

          <nav className="flex items-center gap-4 text-sm font-medium">
            <Link
              to="/library"
              className="text-[var(--bm-muted)] hover:text-[var(--bm-ink)] transition-colors"
            >
              My Library
            </Link>
            <Link
              to="/about"
              className="text-[var(--bm-muted)] hover:text-[var(--bm-ink)] transition-colors"
            >
              About & Legal
            </Link>
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              className="p-2 rounded-xl border border-[var(--bm-border)] bg-[var(--bm-surface)] hover:border-[var(--bm-accent)] transition-colors cursor-pointer"
            >
              {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </nav>
        </div>
      </header>

      <main className="flex-1">{children}</main>

      <footer className="border-t border-[var(--bm-border)] mt-16 py-8 text-sm text-[var(--bm-muted)]">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div>
            <p className="font-medium text-[var(--bm-ink)]">
              Bookmoth — Find any free book. Legally.
            </p>
            <p className="mt-1">
              Aggregates public-domain, open-access, and openly licensed works only.
            </p>
          </div>
          <div className="flex items-center gap-5">
            <Link to="/about" className="hover:text-[var(--bm-ink)] underline underline-offset-4">
              Source credits &amp; DMCA
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
