import { useState } from "react";
import { useMediaQuery } from "@/hooks/useMediaQuery";

const STORAGE_KEY = "socsim.sidebar.compact";

/** The user's choice is remembered; narrow windows are always compact. */
export function useCompactSidebar() {
  const [preferred, setPreferred] = useState(() => localStorage.getItem(STORAGE_KEY) === "true");
  const isNarrow = useMediaQuery("(max-width: 1023px)");

  function toggle() {
    localStorage.setItem(STORAGE_KEY, String(!preferred));
    setPreferred(!preferred);
  }

  return { isCompact: isNarrow || preferred, canToggle: !isNarrow, toggle };
}
