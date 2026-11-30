import { useState } from "react";
import {
  Bookmark,
  BookOpen,
  Check,
  ChevronDown,
  Download,
  ExternalLink,
  Heart,
  KeyRound,
  Library,
  Loader2,
  Sparkles,
} from "lucide-react";
import { downloadBookFile } from "../api/client";
import { useLibrary } from "../hooks/useLibrary";

const TYPE_LABELS = {
  book: "Book",
  comic: "Comic",
  manga: "Manga (EN)",
  manhwa: "Manhwa (EN)",
  textbook: "Textbook",
  paper: "Paper",
  webnovel: "Web novel",
};

function pickDefaultFormat(formats = [], preferred = "epub") {
  if (!formats.length) return null;
  const prefMatch = formats.find((f) => f.type?.toLowerCase() === preferred.toLowerCase());
  return (prefMatch || formats[0]).type;
}

export default function ResultCard({
  item,
  preferredFormat = "epub",
  viewMode = "grid",
  onSelect,
  onToast,
}) {
  const formats = item.formats || [];
  const [selectedFormat, setSelectedFormat] = useState(() =>
    pickDefaultFormat(formats, preferredFormat)
  );
  const [downloading, setDownloading] = useState(false);
  const [progress, setProgress] = useState(null);
  const [done, setDone] = useState(false);
  const [imgError, setImgError] = useState(false);
  const { isFavorite, isInReadingList, toggleFavorite, toggleReadingList, recordDownload } =
    useLibrary();

  const favorited = isFavorite(item.id);
  const bookmarked = isInReadingList(item.id);

  const activeFormat =
    formats.some((f) => f.type === selectedFormat)
      ? selectedFormat
      : pickDefaultFormat(formats, preferredFormat);

  const handleDownload = async (e) => {
    e.stopPropagation();
    if (downloading || !item.download_available) return;
    setDownloading(true);
    setProgress(null);
    setDone(false);

    try {
      const filename = await downloadBookFile({
        itemId: item.id,
        format: activeFormat,
        fallbackTitle: item.title,
        onProgress: (pct) => setProgress(pct),
      });
      recordDownload(item, activeFormat, filename);
      setDone(true);
      onToast?.({ type: "success", message: `Saved ${filename}` });
      setTimeout(() => setDone(false), 2500);
    } catch (err) {
      let msg = "Download failed from upstream source. Please try another format or try again.";
      if (err?.response?.data instanceof Blob) {
        try {
          const text = await err.response.data.text();
          const parsed = JSON.parse(text);
          if (parsed?.detail) msg = parsed.detail;
        } catch {}
      }
      onToast?.({ type: "error", message: msg });
    } finally {
      setDownloading(false);
      setProgress(null);
    }
  };

  const renderPrimaryAction = () => {
    if (item.download_available && formats.length > 0) {
      return (
        <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
          <button
            type="button"
            onClick={handleDownload}
            disabled={downloading}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[var(--bm-accent)] hover:bg-[var(--bm-accent-hover)] disabled:opacity-70 text-[#1F1B16] font-semibold text-sm px-4 py-2 transition-colors cursor-pointer"
          >
            {downloading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>{progress !== null ? `${progress}%` : "Downloading..."}</span>
              </>
            ) : done ? (
              <>
                <Check className="w-4 h-4" />
                <span>Saved</span>
              </>
            ) : (
              <>
                <Download className="w-4 h-4" />
                <span>Download {activeFormat?.toUpperCase()}</span>
              </>
            )}
          </button>

          {formats.length > 1 && (
            <div className="relative">
              <select
                aria-label={`Choose download format for ${item.title}`}
                value={activeFormat || ""}
                onChange={(e) => setSelectedFormat(e.target.value)}
                disabled={downloading}
                className="appearance-none rounded-xl border border-[var(--bm-border)] bg-[var(--bm-bg)] pl-2.5 pr-7 py-2 text-xs font-semibold uppercase cursor-pointer focus:outline-none focus:border-[var(--bm-accent)]"
              >
                {formats.map((f) => (
                  <option key={f.type} value={f.type}>
                    {f.type.toUpperCase()}
                  </option>
                ))}
              </select>
              <ChevronDown
                className="w-3.5 h-3.5 pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 text-[var(--bm-muted)]"
                aria-hidden="true"
              />
            </div>
          )}
        </div>
      );
    }

    if (item.access === "account_required") {
      return (
        <a
          href={item.read_url || "#"}
          target="_blank"
          rel="noopener noreferrer"
          onClick={(e) => e.stopPropagation()}
          className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--bm-border)] bg-[var(--bm-bg)] hover:border-[var(--bm-accent)] px-3.5 py-2 text-sm font-medium transition-colors"
        >
          <KeyRound className="w-4 h-4 text-[var(--bm-accent)]" />
          <span>Get it on source</span>
          <ExternalLink className="w-3.5 h-3.5 text-[var(--bm-muted)]" />
        </a>
      );
    }

    if (item.access === "borrow_only") {
      return (
        <a
          href={item.read_url || "#"}
          target="_blank"
          rel="noopener noreferrer"
          onClick={(e) => e.stopPropagation()}
          className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--bm-border)] bg-[var(--bm-bg)] hover:border-[var(--bm-accent)] px-3.5 py-2 text-sm font-medium text-[var(--bm-muted)] hover:text-[var(--bm-ink)] transition-colors"
        >
          <Library className="w-4 h-4" />
          <span>Borrow only</span>
          <ExternalLink className="w-3.5 h-3.5" />
        </a>
      );
    }

    return (
      <a
        href={item.read_url || "#"}
        target="_blank"
        rel="noopener noreferrer"
        onClick={(e) => e.stopPropagation()}
        className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--bm-border)] bg-[var(--bm-bg)] hover:border-[var(--bm-accent)] px-3.5 py-2 text-sm font-medium transition-colors"
      >
        <BookOpen className="w-4 h-4 text-[var(--bm-accent)]" />
        <span>{item.source_name === "Khan Academy" ? "Learn online" : "Read online"}</span>
        <ExternalLink className="w-3.5 h-3.5 text-[var(--bm-muted)]" />
      </a>
    );
  };

  const isFeatured = Boolean(item.is_best_match);
  const isList = viewMode === "list";

  return (
    <article
      onClick={() => onSelect?.(item)}
      className={`group rounded-2xl border bg-[var(--bm-surface)] p-4 sm:p-5 transition-all cursor-pointer hover:shadow-md flex ${
        isList ? "flex-col sm:flex-row gap-4 sm:items-center" : "flex-col justify-between gap-4"
      } ${
        isFeatured
          ? "border-[var(--bm-accent)] ring-1 ring-[var(--bm-accent)]/30 shadow-sm"
          : "border-[var(--bm-border)] hover:border-[var(--bm-accent)]/70"
      }`}
    >
      <div className={`flex gap-4 ${isList ? "flex-1 items-start" : "items-start"}`}>
        {/* Cover thumbnail */}
        <div className="w-16 h-24 sm:w-20 sm:h-28 rounded-xl overflow-hidden border border-[var(--bm-border)] bg-[var(--bm-bg)] shrink-0 flex items-center justify-center">
          {item.cover_url && !imgError ? (
            <img
              src={item.cover_url}
              alt={`Cover for ${item.title}`}
              loading="lazy"
              onError={() => setImgError(true)}
              className="w-full h-full object-cover"
            />
          ) : (
            <div className="flex flex-col items-center justify-center p-2 text-center text-[var(--bm-muted)]">
              <BookOpen className="w-5 h-5 mb-1 opacity-70" />
              <span className="text-[10px] font-medium uppercase tracking-wider">
                {TYPE_LABELS[item.type] || "Item"}
              </span>
            </div>
          )}
        </div>

        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center gap-1.5">
            {item.badge && (
              <span className="inline-flex items-center gap-1 rounded-full bg-[var(--bm-accent)]/20 text-[#8D5813] dark:text-[#F4C27F] px-2.5 py-0.5 text-xs font-semibold">
                <Sparkles className="w-3 h-3" />
                {item.badge}
              </span>
            )}
            <span className="rounded-full bg-[var(--bm-bg)] border border-[var(--bm-border)] px-2 py-0.5 text-[11px] font-medium text-[var(--bm-muted)]">
              {TYPE_LABELS[item.type] || item.type}
            </span>
            {item.access === "account_required" && (
              <span className="rounded-full bg-amber-500/15 text-amber-800 dark:text-amber-300 px-2 py-0.5 text-[11px] font-medium">
                Free account required
              </span>
            )}
          </div>

          <h3 className="font-semibold text-base leading-snug line-clamp-2 group-hover:text-[var(--bm-accent-hover)] transition-colors">
            {item.title}
          </h3>

          <p className="text-sm text-[var(--bm-muted)] truncate">
            {item.authors?.length ? item.authors.join(", ") : "Unknown author"}
            {item.year ? ` · ${item.year}` : ""}
          </p>

          <div className="flex flex-wrap items-center gap-1.5 pt-0.5 text-xs text-[var(--bm-muted)]">
            <span className="font-medium text-[var(--bm-ink)]">{item.source_name}</span>
            <span>·</span>
            <span className="rounded-md bg-[var(--bm-bg)] px-1.5 py-0.5 border border-[var(--bm-border)]">
              {item.license_label}
            </span>
          </div>
        </div>
      </div>

      <div
        className={`flex flex-wrap items-center justify-between gap-3 pt-2 ${
          isList ? "sm:pt-0 sm:flex-col sm:items-end shrink-0" : "border-t border-[var(--bm-border)]/70"
        }`}
      >
        <div className="flex flex-wrap gap-1 items-center">
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              const added = toggleFavorite(item);
              onToast?.({
                type: "success",
                message: added ? "Added to Favorites" : "Removed from Favorites",
              });
            }}
            aria-label={favorited ? `Remove ${item.title} from favorites` : `Add ${item.title} to favorites`}
            className={`p-1.5 rounded-lg border transition-colors cursor-pointer ${
              favorited
                ? "border-[var(--bm-accent)] text-[var(--bm-accent)] bg-[var(--bm-accent)]/10"
                : "border-[var(--bm-border)] text-[var(--bm-muted)] hover:text-[var(--bm-ink)]"
            }`}
          >
            <Heart className={`w-3.5 h-3.5 ${favorited ? "fill-current" : ""}`} />
          </button>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              const added = toggleReadingList(item);
              onToast?.({
                type: "success",
                message: added ? "Saved to Reading List" : "Removed from Reading List",
              });
            }}
            aria-label={bookmarked ? `Remove ${item.title} from reading list` : `Save ${item.title} to reading list`}
            className={`p-1.5 rounded-lg border transition-colors cursor-pointer mr-1 ${
              bookmarked
                ? "border-[var(--bm-accent)] text-[var(--bm-accent)] bg-[var(--bm-accent)]/10"
                : "border-[var(--bm-border)] text-[var(--bm-muted)] hover:text-[var(--bm-ink)]"
            }`}
          >
            <Bookmark className={`w-3.5 h-3.5 ${bookmarked ? "fill-current" : ""}`} />
          </button>
          {formats.map((f) => (
            <span
              key={f.type}
              className="rounded-md bg-[var(--bm-bg)] px-1.5 py-0.5 text-[11px] font-semibold uppercase text-[var(--bm-muted)] border border-[var(--bm-border)]"
            >
              {f.type}
            </span>
          ))}
        </div>

        {renderPrimaryAction()}
      </div>
    </article>
  );
}
