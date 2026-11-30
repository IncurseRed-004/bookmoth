import { useCallback, useState } from "react";

const PREF_FORMAT_KEY = "bookmoth-preferred-format";

export function useFormatPreference() {
  const [preferredFormat, setPreferredFormatState] = useState(
    () => localStorage.getItem(PREF_FORMAT_KEY) || "epub"
  );

  const setPreferredFormat = useCallback((fmt) => {
    setPreferredFormatState(fmt);
    localStorage.setItem(PREF_FORMAT_KEY, fmt);
  }, []);

  return { preferredFormat, setPreferredFormat };
}
