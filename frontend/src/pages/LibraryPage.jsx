import { useState } from "react";
import { Link } from "react-router-dom";
import { Bookmark, Clock, Download, Heart, Trash2 } from "lucide-react";
import ResultCard from "../components/ResultCard";
import ItemDetailDrawer from "../components/ItemDetailDrawer";
import { useLibrary } from "../hooks/useLibrary";
import { useFormatPreference } from "../hooks/useFormatPreference";

const TABS = [
  { id: "favorites", label: "Favorites", icon: Heart },
  { id: "reading", label: "Reading List", icon: Bookmark },
  { id: "downloads", label: "Download History", icon: Download },
  { id: "searches", label: "Recent Searches", icon: Clock },
];

export default function LibraryPage() {
  const [activeTab, setActiveTab] = useState("favorites");
  const [selectedItem, setSelectedItem] = useState(null);
  const [toast, setToast] = useState(null);
  const { preferredFormat } = useFormatPreference();
  const {
    favorites,
    readingList,
    downloadHistory,
    recentSearches,
    clearDownloadHistory,
    clearRecentSearches,
  } = useLibrary();

  const showToast = (nextToast) => {
    setToast(nextToast);
    setTimeout(() => setToast(null), 3000);
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 space-y-6">
      <div className="space-y-1">
        <h1 className="font-wordmark text-3xl font-bold">My Library</h1>
        <p className="text-sm text-[var(--bm-muted)]">
          Saved favorites, reading list, downloads, and recent searches stored locally in your browser.
        </p>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-[var(--bm-border)] pb-3">
        {TABS.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          const count =
            tab.id === "favorites"
              ? favorites.length
              : tab.id === "reading"
              ? readingList.length
              : tab.id === "downloads"
              ? downloadHistory.length
              : recentSearches.length;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-sm font-medium border transition-colors cursor-pointer ${
                active
                  ? "bg-[var(--bm-accent)] text-[#1F1B16] border-[var(--bm-accent)]"
                  : "bg-[var(--bm-surface)] text-[var(--bm-muted)] border-[var(--bm-border)] hover:border-[var(--bm-accent)]"
              }`}
            >
              <Icon className="w-4 h-4" />
              <span>{tab.label}</span>
              <span className="text-xs opacity-75">({count})</span>
            </button>
          );
        })}
      </div>

      {activeTab === "favorites" && (
        favorites.length ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {favorites.map((item) => (
              <ResultCard
                key={item.id}
                item={item}
                preferredFormat={preferredFormat}
                onSelect={setSelectedItem}
                onToast={showToast}
              />
            ))}
          </div>
        ) : (
          <div className="rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-surface)] p-10 text-center text-sm text-[var(--bm-muted)]">
            No favorites yet. Click the heart icon on any book card to save it here.
          </div>
        )
      )}

      {activeTab === "reading" && (
        readingList.length ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {readingList.map((item) => (
              <ResultCard
                key={item.id}
                item={item}
                preferredFormat={preferredFormat}
                onSelect={setSelectedItem}
                onToast={showToast}
              />
            ))}
          </div>
        ) : (
          <div className="rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-surface)] p-10 text-center text-sm text-[var(--bm-muted)]">
            Your reading list is empty. Click the bookmark icon on any card to add it.
          </div>
        )
      )}

      {activeTab === "downloads" && (
        <div className="space-y-3">
          {downloadHistory.length > 0 && (
            <div className="flex justify-end">
              <button
                type="button"
                onClick={clearDownloadHistory}
                className="inline-flex items-center gap-1.5 text-xs text-[var(--bm-muted)] hover:text-[var(--bm-ink)] cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Clear history
              </button>
            </div>
          )}
          {downloadHistory.length ? (
            <ul className="space-y-2">
              {downloadHistory.map((entry, idx) => (
                <li
                  key={`${entry.id}-${idx}`}
                  className="rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-surface)] px-4 py-3 flex items-center justify-between gap-4 text-sm"
                >
                  <div>
                    <p className="font-medium">{entry.title}</p>
                    <p className="text-xs text-[var(--bm-muted)]">
                      {entry.source_name} · {entry.format?.toUpperCase()} · {entry.filename}
                    </p>
                  </div>
                  <span className="text-xs text-[var(--bm-muted)] shrink-0">
                    {new Date(entry.downloadedAt).toLocaleDateString()}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <div className="rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-surface)] p-10 text-center text-sm text-[var(--bm-muted)]">
              No downloads recorded yet.
            </div>
          )}
        </div>
      )}

      {activeTab === "searches" && (
        <div className="space-y-3">
          {recentSearches.length > 0 && (
            <div className="flex justify-end">
              <button
                type="button"
                onClick={clearRecentSearches}
                className="inline-flex items-center gap-1.5 text-xs text-[var(--bm-muted)] hover:text-[var(--bm-ink)] cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Clear searches
              </button>
            </div>
          )}
          {recentSearches.length ? (
            <div className="flex flex-wrap gap-2">
              {recentSearches.map((q) => (
                <Link
                  key={q}
                  to={`/search?q=${encodeURIComponent(q)}`}
                  className="rounded-full border border-[var(--bm-border)] bg-[var(--bm-surface)] hover:border-[var(--bm-accent)] px-4 py-2 text-sm font-medium transition-colors"
                >
                  {q}
                </Link>
              ))}
            </div>
          ) : (
            <div className="rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-surface)] p-10 text-center text-sm text-[var(--bm-muted)]">
              No recent searches yet.
            </div>
          )}
        </div>
      )}

      <ItemDetailDrawer
        item={selectedItem}
        onClose={() => setSelectedItem(null)}
        onToast={showToast}
      />

      {toast && (
        <div
          role="status"
          className="fixed bottom-5 right-5 z-50 rounded-xl px-4 py-3 text-sm font-medium shadow-lg border bg-[#1F1B16] text-[#FAF8F5] border-[var(--bm-accent)]"
        >
          {toast.message}
        </div>
      )}
    </div>
  );
}
