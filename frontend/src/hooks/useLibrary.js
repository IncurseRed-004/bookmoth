import { useCallback, useEffect, useState } from "react";

const STORAGE_KEYS = {
  favorites: "bookmoth-favorites",
  readingList: "bookmoth-reading-list",
  downloads: "bookmoth-download-history",
  searches: "bookmoth-recent-searches",
};

const SYNC_EVENT = "bookmoth-library-sync";

function readJson(key, fallback = []) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

function writeJson(key, value) {
  localStorage.setItem(key, JSON.stringify(value));
  window.dispatchEvent(new CustomEvent(SYNC_EVENT));
}

export function useLibrary() {
  const [favorites, setFavorites] = useState(() => readJson(STORAGE_KEYS.favorites));
  const [readingList, setReadingList] = useState(() => readJson(STORAGE_KEYS.readingList));
  const [downloadHistory, setDownloadHistory] = useState(() => readJson(STORAGE_KEYS.downloads));
  const [recentSearches, setRecentSearches] = useState(() => readJson(STORAGE_KEYS.searches));

  useEffect(() => {
    const refresh = () => {
      setFavorites(readJson(STORAGE_KEYS.favorites));
      setReadingList(readJson(STORAGE_KEYS.readingList));
      setDownloadHistory(readJson(STORAGE_KEYS.downloads));
      setRecentSearches(readJson(STORAGE_KEYS.searches));
    };
    window.addEventListener(SYNC_EVENT, refresh);
    window.addEventListener("storage", refresh);
    return () => {
      window.removeEventListener(SYNC_EVENT, refresh);
      window.removeEventListener("storage", refresh);
    };
  }, []);

  const isFavorite = useCallback(
    (id) => favorites.some((item) => item.id === id),
    [favorites]
  );

  const isInReadingList = useCallback(
    (id) => readingList.some((item) => item.id === id),
    [readingList]
  );

  const toggleFavorite = useCallback((item) => {
    const current = readJson(STORAGE_KEYS.favorites);
    const exists = current.some((x) => x.id === item.id);
    const next = exists ? current.filter((x) => x.id !== item.id) : [item, ...current].slice(0, 100);
    writeJson(STORAGE_KEYS.favorites, next);
    return !exists;
  }, []);

  const toggleReadingList = useCallback((item) => {
    const current = readJson(STORAGE_KEYS.readingList);
    const exists = current.some((x) => x.id === item.id);
    const next = exists ? current.filter((x) => x.id !== item.id) : [item, ...current].slice(0, 100);
    writeJson(STORAGE_KEYS.readingList, next);
    return !exists;
  }, []);

  const recordDownload = useCallback((item, format, filename) => {
    const current = readJson(STORAGE_KEYS.downloads);
    const entry = {
      id: item.id,
      title: item.title,
      authors: item.authors || [],
      source_name: item.source_name,
      format,
      filename,
      downloadedAt: new Date().toISOString(),
    };
    const next = [entry, ...current].slice(0, 50);
    writeJson(STORAGE_KEYS.downloads, next);
  }, []);

  const recordSearch = useCallback((query) => {
    const clean = (query || "").trim();
    if (!clean) return;
    const current = readJson(STORAGE_KEYS.searches);
    const next = [clean, ...current.filter((q) => q.toLowerCase() !== clean.toLowerCase())].slice(0, 10);
    writeJson(STORAGE_KEYS.searches, next);
  }, []);

  const clearDownloadHistory = useCallback(() => writeJson(STORAGE_KEYS.downloads, []), []);
  const clearRecentSearches = useCallback(() => writeJson(STORAGE_KEYS.searches, []), []);

  return {
    favorites,
    readingList,
    downloadHistory,
    recentSearches,
    isFavorite,
    isInReadingList,
    toggleFavorite,
    toggleReadingList,
    recordDownload,
    recordSearch,
    clearDownloadHistory,
    clearRecentSearches,
  };
}
