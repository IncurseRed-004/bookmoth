import { useEffect, useState } from "react";
import { BookOpen, Check, Download, ExternalLink, Loader2, Share2, X } from "lucide-react";
import { downloadBookFile } from "../api/client";

export default function ItemDetailDrawer({ item, onClose, onToast }) {
  const [downloadingFmt, setDownloadingFmt] = useState(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!item) return;
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [item, onClose]);

  if (!item) return null;

  const handleDownloadFormat = async (fmt) => {
    setDownloadingFmt(fmt);
    try {
      const filename = await downloadBookFile({
        itemId: item.id,
        format: fmt,
        fallbackTitle: item.title,
      });
      onToast?.({ type: "success", message: `Saved ${filename}` });
    } catch {
      onToast?.({ type: "error", message: `Could not download ${fmt.toUpperCase()} right now.` });
    } finally {
      setDownloadingFmt(null);
    }
  };

  const handleShare = async () => {
    const url = `${window.location.origin}/search?q=${encodeURIComponent(item.title)}`;
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      onToast?.({ type: "success", message: "Share link copied to clipboard." });
      setTimeout(() => setCopied(false), 2000);
    } catch {
      onToast?.({ type: "error", message: "Could not copy link." });
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/45 backdrop-blur-xs"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby="drawer-title"
    >
      <div
        className="w-full max-w-lg bg-[var(--bm-surface)] text-[var(--bm-ink)] h-full overflow-y-auto shadow-2xl border-l border-[var(--bm-border)] p-6 space-y-6"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4">
          <div className="space-y-1">
            <span className="text-xs font-semibold uppercase tracking-wider text-[var(--bm-accent)]">
              {item.source_name}
            </span>
            <h2 id="drawer-title" className="font-wordmark text-2xl font-bold leading-tight">
              {item.title}
            </h2>
            <p className="text-sm text-[var(--bm-muted)]">
              {item.authors?.length ? item.authors.join(", ") : "Unknown author"}
              {item.year ? ` · ${item.year}` : ""}
              {item.language ? ` · ${item.language.toUpperCase()}` : ""}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close details"
            className="p-2 rounded-xl border border-[var(--bm-border)] hover:border-[var(--bm-accent)] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {item.cover_url && (
          <img
            src={item.cover_url}
            alt={`Cover for ${item.title}`}
            className="w-36 rounded-xl border border-[var(--bm-border)] shadow-sm"
          />
        )}

        <div className="rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-bg)] p-4 space-y-1.5 text-sm">
          <div>
            <span className="font-medium">License &amp; Rights:</span>{" "}
            <span>{item.license_label}</span>
          </div>
          <div>
            <span className="font-medium">Attribution:</span>{" "}
            <span className="text-[var(--bm-muted)]">{item.attribution || item.source_name}</span>
          </div>
        </div>

        {item.description && (
          <div className="space-y-1.5">
            <h3 className="text-sm font-semibold">About this work</h3>
            <p className="text-sm text-[var(--bm-muted)] leading-relaxed">{item.description}</p>
          </div>
        )}

        {item.download_available && item.formats?.length > 0 && (
          <div className="space-y-2.5">
            <h3 className="text-sm font-semibold">Direct Legal Downloads</h3>
            <div className="flex flex-wrap gap-2">
              {item.formats.map((f) => (
                <button
                  key={f.type}
                  type="button"
                  disabled={downloadingFmt === f.type}
                  onClick={() => handleDownloadFormat(f.type)}
                  className="inline-flex items-center gap-2 rounded-xl bg-[var(--bm-accent)] hover:bg-[var(--bm-accent-hover)] text-[#1F1B16] font-semibold text-sm px-4 py-2.5 cursor-pointer disabled:opacity-70"
                >
                  {downloadingFmt === f.type ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Download className="w-4 h-4" />
                  )}
                  <span>Download {f.type.toUpperCase()}</span>
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-[var(--bm-border)]">
          {item.read_url && (
            <a
              href={item.read_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 rounded-xl border border-[var(--bm-border)] px-4 py-2 text-sm font-medium hover:border-[var(--bm-accent)]"
            >
              <BookOpen className="w-4 h-4" />
              <span>
                {item.access === "account_required" ? "Open on source (free account)" : "View on source"}
              </span>
              <ExternalLink className="w-3.5 h-3.5 text-[var(--bm-muted)]" />
            </a>
          )}

          <button
            type="button"
            onClick={handleShare}
            className="inline-flex items-center gap-2 rounded-xl border border-[var(--bm-border)] px-4 py-2 text-sm font-medium hover:border-[var(--bm-accent)] cursor-pointer"
          >
            {copied ? <Check className="w-4 h-4 text-emerald-600" /> : <Share2 className="w-4 h-4" />}
            <span>{copied ? "Copied" : "Share"}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
