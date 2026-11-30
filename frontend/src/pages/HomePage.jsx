import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import SearchBar from "../components/SearchBar";
import ResultCard from "../components/ResultCard";
import ItemDetailDrawer from "../components/ItemDetailDrawer";
import { fetchFeatured } from "../api/client";
import { useFormatPreference } from "../hooks/useFormatPreference";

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

export default function HomePage() {
  const [query, setQuery] = useState("");
  const [selectedType, setSelectedType] = useState("all");
  const [selectedItem, setSelectedItem] = useState(null);
  const [toast, setToast] = useState(null);
  const navigate = useNavigate();
  const { preferredFormat } = useFormatPreference();

  const { data: featured, isError: featuredError } = useQuery({
    queryKey: ["featured-catalog"],
    queryFn: fetchFeatured,
    staleTime: 1000 * 60 * 30,
  });

  const showToast = (nextToast) => {
    setToast(nextToast);
    setTimeout(() => setToast(null), 3500);
  };

  const handleSubmit = (val) => {
    const trimmed = (val ?? query).trim();
    if (!trimmed && selectedType === "all") return;
    const params = new URLSearchParams();
    if (trimmed) params.set("q", trimmed);
    if (selectedType !== "all") params.set("type", selectedType);
    navigate(`/search?${params.toString()}`);
  };

  const handleCategoryClick = (catId) => {
    setSelectedType(catId);
    const trimmed = query.trim();
    if (trimmed) {
      const params = new URLSearchParams({ q: trimmed });
      if (catId !== "all") params.set("type", catId);
      navigate(`/search?${params.toString()}`);
    } else if (catId !== "all") {
      navigate(`/search?type=${catId}`);
    }
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12 sm:py-16 space-y-16">
      {/* Hero */}
      <section className="max-w-3xl mx-auto text-center space-y-6">
        <div className="space-y-3">
          <h1 className="font-wordmark text-4xl sm:text-5xl font-bold tracking-tight">
            Find any free book. Legally.
          </h1>
          <p className="text-base sm:text-lg text-[var(--bm-muted)] max-w-2xl mx-auto">
            Search across public-domain libraries, OpenStax textbooks, open-access journals, and
            free comics — and download directly in one click.
          </p>
        </div>

        <div className="max-w-2xl mx-auto space-y-4">
          <SearchBar value={query} onChange={setQuery} onSubmit={handleSubmit} autoFocus />

          <div className="flex flex-wrap justify-center gap-2">
            {CATEGORIES.map((cat) => {
              const active = selectedType === cat.id;
              return (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => handleCategoryClick(cat.id)}
                  className={`px-3.5 py-1.5 rounded-full text-sm font-medium transition-colors cursor-pointer border ${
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
        </div>
      </section>

      {featuredError && (
        <div className="rounded-2xl border border-amber-500/30 bg-amber-500/10 p-4 text-center text-sm text-amber-900 dark:text-amber-200">
          Could not load featured books from the Bookmoth API. If deployed on Vercel, ensure{" "}
          <code className="px-1">VITE_API_BASE_URL</code> and Render{" "}
          <code className="px-1">CORS_ALLOWED_ORIGINS</code> are configured.
        </div>
      )}

      {/* Popular free classics */}
      {featured?.classics?.length > 0 && (
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-wordmark text-xl font-bold">Popular free classics</h2>
            <button
              type="button"
              onClick={() => navigate("/search?q=jane+austen&type=book")}
              className="text-sm font-medium text-[var(--bm-muted)] hover:text-[var(--bm-ink)] cursor-pointer"
            >
              Explore classics &rarr;
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {featured.classics.map((item) => (
              <ResultCard
                key={item.id}
                item={item}
                preferredFormat={preferredFormat}
                onSelect={setSelectedItem}
                onToast={showToast}
              />
            ))}
          </div>
        </section>
      )}

      {/* Free OpenStax textbooks */}
      {featured?.textbooks?.length > 0 && (
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-wordmark text-xl font-bold">Free OpenStax textbooks</h2>
            <button
              type="button"
              onClick={() => navigate("/search?q=calculus&type=textbook")}
              className="text-sm font-medium text-[var(--bm-muted)] hover:text-[var(--bm-ink)] cursor-pointer"
            >
              Browse textbooks &rarr;
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {featured.textbooks.map((item) => (
              <ResultCard
                key={item.id}
                item={item}
                preferredFormat={preferredFormat}
                onSelect={setSelectedItem}
                onToast={showToast}
              />
            ))}
          </div>
        </section>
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
