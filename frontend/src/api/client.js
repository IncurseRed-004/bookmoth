import axios from "axios";

const baseURL = import.meta.env.VITE_API_BASE_URL || "";

export const apiClient = axios.create({
  baseURL,
  timeout: 60000, // Accommodates free-tier Render cold-start wakeups (~30-50s)
});

export async function fetchHealth() {
  const { data } = await apiClient.get("/api/health/");
  return data;
}

export async function fetchFeatured() {
  const { data } = await apiClient.get("/api/featured/");
  return data;
}

export async function fetchPopularSearches() {
  const { data } = await apiClient.get("/api/popular/");
  return data;
}

export async function searchCatalog({
  q,
  type = "",
  lang = "",
  format = "",
  sort = "best",
  yearFrom = "",
  yearTo = "",
  exact = false,
  page = 1,
}) {
  const params = { q };
  if (type && type !== "all") params.type = type;
  if (lang) params.lang = lang;
  if (format) params.format = format;
  if (sort) params.sort = sort;
  if (yearFrom) params.year_from = yearFrom;
  if (yearTo) params.year_to = yearTo;
  if (exact) params.exact = "1";
  if (page > 1) params.page = page;
  const { data } = await apiClient.get("/api/search/", { params });
  return data;
}

export async function fetchSuggestions(q) {
  const { data } = await apiClient.get("/api/suggest/", { params: { q } });
  return data;
}

export async function fetchItemDetail(itemId) {
  const { data } = await apiClient.get(`/api/item/${encodeURIComponent(itemId)}/`);
  return data;
}

/**
 * Stream a file through Bookmoth's backend download proxy as a Blob and trigger
 * a browser file save. Never exposes external source URLs to the user.
 */
export async function downloadBookFile({ itemId, format, fallbackTitle, onProgress }) {
  const params = format ? { format } : {};
  const response = await apiClient.get(`/api/download/${itemId}/`, {
    params,
    responseType: "blob",
    timeout: 300000,
    onDownloadProgress: (progressEvent) => {
      if (!onProgress) return;
      if (progressEvent.total) {
        const pct = Math.min(99, Math.round((progressEvent.loaded * 100) / progressEvent.total));
        onProgress(pct);
      } else {
        onProgress(null);
      }
    },
  });

  // Extract filename from Content-Disposition if present
  const disposition = response.headers["content-disposition"] || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const safeBase = (fallbackTitle || "bookmoth-download")
    .replace(/[^a-zA-Z0-9._-]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 70);
  const filename = match?.[1] || `${safeBase || "book"}.${format || "bin"}`;

  const blobUrl = URL.createObjectURL(response.data);
  const anchor = document.createElement("a");
  anchor.href = blobUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(blobUrl), 2500);

  return filename;
}
