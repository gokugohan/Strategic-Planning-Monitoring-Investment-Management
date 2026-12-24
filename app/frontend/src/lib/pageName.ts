"use client";

import { createContext, useContext, useEffect } from "react";

export const PageNameContext = createContext<(name: string) => void>(() => {});

/** Names the record or subpage that is open, for the path at the top and the
 * browser tab. */
export function usePageName(name: string | null | undefined) {
  const set = useContext(PageNameContext);
  useEffect(() => {
    set(name ?? "");
    return () => set("");
  }, [name, set]);
}
