import { useEffect, useRef, useState } from "react";
import { Clock, Search, X } from "lucide-react";
import { fetchSuggestions } from "../api/client";
import { useLibrary } from "../hooks/useLibrary";

export default function SearchBar({
  value,
  onChange,
  onSubmit,
  placeholder = "Search books, comics, textbooks, or papers...",
  autoFocus = false,
  compact = false,
}) {
  const [open, setOpen] = useState(false);
  const [suggestions, setSuggestions] = useState([]);
  const [activeIndex, setActiveIndex] = useState(-1);
  const wrapperRef = useRef(null);
  const { recentSearches } = useLibrary();

  // Debounced 250ms autocomplete query
  useEffect(() => {
    const trimmed = (value || "").trim();
    if (trimmed.length < 2) {
      setSuggestions([]);
      setActiveIndex(-1);
      return;
    }

    const timer = setTimeout(async () => {
      try {
        const res = await fetchSuggestions(trimmed);
        setSuggestions(res.suggestions || []);
        setActiveIndex(-1);
      } catch {
        setSuggestions([]);
      }
    }, 250);

    return () => clearTimeout(timer);
  }, [value]);

  useEffect(() => {
    const handleOutside = (e) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  const trimmed = (value || "").trim();
  const showingRecent = open && trimmed.length < 2 && recentSearches.length > 0;
  const showingSuggestions = open && trimmed.length >= 2 && suggestions.length > 0;
  const dropdownItems = showingRecent
    ? recentSearches.slice(0, 6).map((q) => ({ title: q, isRecent: true }))
    : showingSuggestions
    ? suggestions
    : [];

  const selectAndSubmit = (text) => {
    onChange(text);
    setOpen(false);
    onSubmit?.(text);
  };

  const handleFormSubmit = (e) => {
    e.preventDefault();
    if (activeIndex >= 0 && dropdownItems[activeIndex]) {
      selectAndSubmit(dropdownItems[activeIndex].title);
      return;
    }
    setOpen(false);
    onSubmit?.(value);
  };

  const handleKeyDown = (e) => {
    if (!dropdownItems.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((prev) => (prev + 1) % dropdownItems.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((prev) => (prev <= 0 ? dropdownItems.length - 1 : prev - 1));
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  return (
    <div ref={wrapperRef} className="relative w-full">
      <form onSubmit={handleFormSubmit} className="w-full" role="search">
        <div
          className={`flex items-center gap-2 rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-surface)] shadow-sm focus-within:border-[var(--bm-accent)] focus-within:ring-2 focus-within:ring-[var(--bm-accent)]/25 transition-all ${
            compact ? "p-1.5" : "p-2"
          }`}
        >
          <Search className="w-5 h-5 ml-3 text-[var(--bm-muted)] shrink-0" aria-hidden="true" />
          <input
            type="search"
            role="combobox"
            aria-expanded={dropdownItems.length > 0}
            aria-autocomplete="list"
            value={value}
            onFocus={() => setOpen(true)}
            onChange={(e) => {
              onChange(e.target.value);
              setOpen(true);
            }}
            onKeyDown={handleKeyDown}
            placeholder={placeholder}
            autoFocus={autoFocus}
            aria-label="Search legal books, comics, textbooks, and papers"
            className={`w-full bg-transparent px-2 text-base focus:outline-none ${
              compact ? "py-1.5" : "py-2.5"
            }`}
          />
          {value && (
            <button
              type="button"
              onClick={() => {
                onChange("");
                setSuggestions([]);
              }}
              aria-label="Clear search"
              className="p-1.5 rounded-lg text-[var(--bm-muted)] hover:text-[var(--bm-ink)] hover:bg-[var(--bm-bg)] transition-colors cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          )}
          <button
            type="submit"
            className={`rounded-xl bg-[var(--bm-accent)] hover:bg-[var(--bm-accent-hover)] text-[#1F1B16] font-semibold text-sm transition-colors cursor-pointer shrink-0 ${
              compact ? "px-4 py-2" : "px-5 py-2.5"
            }`}
          >
            Search
          </button>
        </div>
      </form>

      {dropdownItems.length > 0 && (
        <ul
          role="listbox"
          className="absolute left-0 right-0 mt-2 rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-surface)] shadow-lg overflow-hidden z-40 text-left"
        >
          {showingRecent && (
            <li className="px-4 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--bm-muted)] border-b border-[var(--bm-border)]/60">
              Recent searches
            </li>
          )}
          {dropdownItems.map((entry, idx) => (
            <li key={`${entry.title}-${idx}`} role="option" aria-selected={idx === activeIndex}>
              <button
                type="button"
                onMouseDown={(e) => {
                  e.preventDefault();
                  selectAndSubmit(entry.title);
                }}
                className={`w-full px-4 py-2.5 flex items-center justify-between gap-3 text-sm transition-colors cursor-pointer ${
                  idx === activeIndex
                    ? "bg-[var(--bm-accent)]/15 text-[var(--bm-ink)]"
                    : "hover:bg-[var(--bm-bg)]"
                }`}
              >
                <span className="flex items-center gap-2.5 min-w-0">
                  {entry.isRecent ? (
                    <Clock className="w-3.5 h-3.5 text-[var(--bm-muted)] shrink-0" />
                  ) : (
                    <Search className="w-3.5 h-3.5 text-[var(--bm-muted)] shrink-0" />
                  )}
                  <span className="truncate font-medium">{entry.title}</span>
                  {entry.author && (
                    <span className="truncate text-xs text-[var(--bm-muted)]">
                      — {entry.author}
                    </span>
                  )}
                </span>
                {entry.source && (
                  <span className="text-[11px] text-[var(--bm-muted)] shrink-0">
                    {entry.source}
                  </span>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
