import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AlertCircle, LayoutGrid, List } from "lucide-react";
import SearchBar from "../components/SearchBar";
import ResultCard from "../components/ResultCard";
import ItemDetailDrawer from "../components/ItemDetailDrawer";
import MothLogo from "../components/MothLogo";
import { searchCatalog } from "../api/client";
import { useFormatPreference } from "../hooks/useFormatPreference";
import { useLibrary } from "../hooks/useLibrary";

const CATEGORIES = [
  { id: "all", label: "All" },
  { id: "book", label: "Books" },
  { id: "comic", label: "Comics" },
  { id: "manga", label: "Manga (EN)" },
  { id: "manhwa", label: "Manhwa (EN)" },
  { id: "textbook", label: "Textbooks" },
  { id: "paper", label: "Research papers" },
  { id: "webnovel", label: "Web novels" },
];

export default function SearchResultsPage() {
  const [params, setParams] = useSearchParams();
  const query = params.get("q") || "";
  const type = params.get("type") || "all";
  const format = params.get("format") || "";
  const lang = params.get("lang") || "";
  const yearRange = params.get("year") || "";
  const exact = params.get("exact") === "1";
  const sort = params.get("sort") || "best";
  const page = Math.max(1, parseInt(params.get("page") || "1", 10) || 1);

  const [draftQuery, setDraftQuery] = useState(query);
  const [viewMode, setViewMode] = useState("grid");
  const [selectedItem, setSelectedItem] = useState(null);
  const [toast, setToast] = useState(null);
  const { preferredFormat, setPreferredFormat } = useFormatPreference();
  const { recordSearch } = useLibrary();

  useEffect(() => {
    setDraftQuery(query);
    if (query.trim()) {
      recordSearch(query.trim());
    }
  }, [query, recordSearch]);

  const showToast = (nextToast) => {
    setToast(nextToast);
    setTimeout(() => setToast(null), 3500);
  };

  const updateParam = (key, value) => {
    const next = new URLSearchParams(params);
    if (!value || value === "all") {
      next.delete(key);
    } else {
      next.set(key, value);
    }
    if (key !== "page") {
      next.delete("page");
    }
    setParams(next);
  };

  const yearFrom = yearRange === "2020" ? "2020" : yearRange === "2010" ? "2010" : yearRange === "2000" ? "2000" : "";
  const yearTo = yearRange === "classic" ? "1950" : "";

  const { data, isLoading, isError } = useQuery({
    queryKey: ["search", query, type, lang, format, yearRange, exact, sort, page],
    queryFn: () =>
      searchCatalog({ q: query, type, lang, format, yearFrom, yearTo, exact, sort, page }),
    enabled: Boolean(query.trim() || (type && type !== "all")),
    staleTime: 1000 * 60 * 5,
  });

  const failedSources = Object.entries(data?.sources_status || {})
    .filter(([, status]) => status !== "ok")
    .map(([slug]) => slug);

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      {/* Top Search & Category Chips */}
      <div className="space-y-4">
        <SearchBar
          compact
          value={draftQuery}
          onChange={setDraftQuery}
          onSubmit={(val) => updateParam("q", (val ?? draftQuery).trim())}
        />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            {CATEGORIES.map((cat) => {
              const active = type === cat.id;
              return (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => updateParam("type", cat.id)}
                  className={`px-3 py-1 rounded-full text-xs sm:text-sm font-medium border transition-colors cursor-pointer ${
                    active
                      ? "bg-[var(--bm-accent)] text-[#1F1B16] border-[var(--bm-accent)]"
                      : "bg-[var(--bm-surface)] text-[var(--bm-muted)] border-[var(--bm-border)] hover:border-[var(--bm-accent)]"
                  }`}
                >
                  {cat.label}
                </button>
              );
            })}
          </div>

          {/* Filters + Sort + View Toggle */}
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              aria-label="Filter by format"
              value={format}
              onChange={(e) => updateParam("format", e.target.value)}
              className="rounded-xl border border-[var(--bm-border)] bg-[var(--bm-surface)] px-2.5 py-1.5 cursor-pointer"
            >
              <option value="">All formats</option>
              <option value="epub">EPUB</option>
              <option value="pdf">PDF</option>
              <option value="azw3">AZW3</option>
              <option value="mobi">MOBI</option>
              <option value="cbz">CBZ</option>
            </select>

            <select
              aria-label="Filter by language"
              value={lang}
              onChange={(e) => updateParam("lang", e.target.value)}
              className="rounded-xl border border-[var(--bm-border)] bg-[var(--bm-surface)] px-2.5 py-1.5 cursor-pointer"
            >
              <option value="">All languages</option>
              <option value="en">English</option>
              <option value="fr">French</option>
              <option value="de">German</option>
              <option value="es">Spanish</option>
            </select>

            <select
              aria-label="Filter by year"
              value={yearRange}
              onChange={(e) => updateParam("year", e.target.value)}
              className="rounded-xl border border-[var(--bm-border)] bg-[var(--bm-surface)] px-2.5 py-1.5 cursor-pointer"
            >
              <option value="">Any year</option>
              <option value="2020">2020 or newer</option>
              <option value="2010">2010 or newer</option>
              <option value="2000">2000 or newer</option>
              <option value="classic">Before 1950</option>
            </select>

            <select
              aria-label="Preferred download format"
              value={preferredFormat}
              onChange={(e) => setPreferredFormat(e.target.value)}
              className="rounded-xl border border-[var(--bm-border)] bg-[var(--bm-surface)] px-2.5 py-1.5 cursor-pointer"
              title="Default download format"
            >
              <option value="epub">Default: EPUB</option>
              <option value="pdf">Default: PDF</option>
              <option value="mobi">Default: MOBI</option>
            </select>

            <select
              aria-label="Sort results"
              value={sort}
              onChange={(e) => updateParam("sort", e.target.value)}
              className="rounded-xl border border-[var(--bm-border)] bg-[var(--bm-surface)] px-2.5 py-1.5 cursor-pointer"
            >
              <option value="best">Sort: Best match</option>
              <option value="newest">Sort: Newest</option>
              <option value="az">Sort: A–Z</option>
            </select>

            <div className="inline-flex rounded-xl border border-[var(--bm-border)] bg-[var(--bm-surface)] p-0.5">
              <button
                type="button"
                onClick={() => setViewMode("grid")}
                aria-label="Grid view"
                className={`p-1.5 rounded-lg cursor-pointer ${
                  viewMode === "grid" ? "bg-[var(--bm-accent)] text-[#1F1B16]" : "text-[var(--bm-muted)]"
                }`}
              >
                <LayoutGrid className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={() => setViewMode("list")}
                aria-label="List view"
                className={`p-1.5 rounded-lg cursor-pointer ${
                  viewMode === "list" ? "bg-[var(--bm-accent)] text-[#1F1B16]" : "text-[var(--bm-muted)]"
                }`}
              >
                <List className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Web novels / Manga / Manhwa legal notices */}
      {type === "webnovel" && (
        <div className="rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-surface)] px-4 py-3 text-sm text-[var(--bm-muted)]">
          <strong className="text-[var(--bm-ink)]">Web novels / Read online:</strong> Downloads
          depend on author permission / platform features. Bookmoth provides outbound links only.
        </div>
      )}
      {(type === "manga" || type === "manhwa") && (
        <div className="rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-surface)] px-4 py-3 text-sm text-[var(--bm-muted)]">
          <strong className="text-[var(--bm-ink)]">Official English-Translated {type === "manhwa" ? "Manhwa" : "Manga"}:</strong>{" "}
          Links go directly to official licensed English publishers (MANGA Plus, WEBTOON, Tapas,
          Tappytoon, VIZ) for legal reading online — no unofficial scanlations.
        </div>
      )}

      {/* Partial failure notice */}
      {failedSources.length > 0 && !isLoading && (
        <div className="flex items-center gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-900 dark:text-amber-200">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>
            Showing available results. Some sources timed out or were unavailable:{" "}
            {failedSources.join(", ")}.
          </span>
        </div>
      )}

      {/* Loading state with moth flutter + skeletons */}
      {isLoading && (
        <div className="space-y-6 py-4">
          <div className="flex flex-col items-center justify-center gap-1.5 text-sm text-[var(--bm-muted)]">
            <div className="flex items-center gap-3">
              <MothLogo size={28} flutter showWordmark={false} />
              <span>Searching legal libraries across the web...</span>
            </div>
            <span className="text-xs opacity-80">
              First request on free hosting may take ~30s while the API wakes up.
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {[1, 2, 3, 4].map((n) => (
              <div
                key={n}
                className="h-40 rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-surface)] animate-pulse"
              />
            ))}
          </div>
        </div>
      )}

      {isError && (
        <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-6 text-center text-sm">
          Could not reach the Bookmoth search service. Please verify the backend is running.
        </div>
      )}

      {!isLoading && !isError && data && (
        <>
          {data.corrected_query && data.original_query && (
            <div className="rounded-2xl border border-[var(--bm-accent)]/40 bg-[var(--bm-accent)]/10 px-4 py-3 text-sm">
              Showing results for{" "}
              <strong className="font-semibold">&ldquo;{data.corrected_query}&rdquo;</strong>
              {" — "}
              <button
                type="button"
                onClick={() => updateParam("exact", "1")}
                className="underline underline-offset-4 font-medium hover:text-[var(--bm-accent-hover)] cursor-pointer"
              >
                search instead for &ldquo;{data.original_query}&rdquo;
              </button>
            </div>
          )}

          <div className="text-sm text-[var(--bm-muted)]">
            {data.total} {data.total === 1 ? "result" : "results"}
            {data.query
              ? ` for "${data.query}"`
              : ` in ${CATEGORIES.find((c) => c.id === type)?.label || "Catalog"}`}
          </div>

          {data.results.length === 0 ? (
            <div className="rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-surface)] p-12 text-center space-y-2">
              <p className="font-wordmark text-lg font-semibold">
                No pages found. Try another title.
              </p>
              <p className="text-sm text-[var(--bm-muted)]">
                Check your spelling or switch category filters above.
              </p>
            </div>
          ) : (
            <div
              className={
                viewMode === "grid"
                  ? "grid grid-cols-1 md:grid-cols-2 gap-4"
                  : "flex flex-col gap-3"
              }
            >
              {data.results.map((item) => (
                <ResultCard
                  key={item.id}
                  item={item}
                  preferredFormat={preferredFormat}
                  viewMode={viewMode}
                  onSelect={setSelectedItem}
                  onToast={showToast}
                />
              ))}
            </div>
          )}

          {data.total > (data.page_size || 30) && (
            <div className="flex items-center justify-center gap-3 pt-4">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => {
                  updateParam("page", page > 2 ? String(page - 1) : "");
                  window.scrollTo({ top: 0, behavior: "smooth" });
                }}
                className="rounded-xl border border-[var(--bm-border)] bg-[var(--bm-surface)] px-4 py-2 text-sm font-medium disabled:opacity-40 hover:border-[var(--bm-accent)] cursor-pointer disabled:cursor-not-allowed"
              >
                Previous
              </button>
              <span className="text-sm text-[var(--bm-muted)]">
                Page {page} of {Math.ceil(data.total / (data.page_size || 30))}
              </span>
              <button
                type="button"
                disabled={page >= Math.ceil(data.total / (data.page_size || 30))}
                onClick={() => {
                  updateParam("page", String(page + 1));
                  window.scrollTo({ top: 0, behavior: "smooth" });
                }}
                className="rounded-xl border border-[var(--bm-border)] bg-[var(--bm-surface)] px-4 py-2 text-sm font-medium disabled:opacity-40 hover:border-[var(--bm-accent)] cursor-pointer disabled:cursor-not-allowed"
              >
                Next
              </button>
            </div>
          )}
        </>
      )}

      <ItemDetailDrawer
        item={selectedItem}
        onClose={() => setSelectedItem(null)}
        onToast={showToast}
      />

      {toast && (
        <div
          role="status"
          className={`fixed bottom-5 right-5 z-50 rounded-xl px-4 py-3 text-sm font-medium shadow-lg border ${
            toast.type === "error"
              ? "bg-red-950 text-red-100 border-red-700"
              : "bg-[#1F1B16] text-[#FAF8F5] border-[var(--bm-accent)]"
          }`}
        >
          {toast.message}
        </div>
      )}
    </div>
  );
}
