import { ACCOUNT_TEXT } from "./account";
import { COMMON_TEXT } from "./common";
import { OFFICIAL_DATA } from "./officialData";
import { PAGES_TEXT } from "./pages";
import { PHRASES } from "./phrases";
import { PUBLIC_INDICATORS } from "./publicIndicators";
import { SHELL_TEXT } from "./shell";
import type { Texts } from "./types";

const ALL: Texts = { ...COMMON_TEXT, ...SHELL_TEXT, ...ACCOUNT_TEXT, ...PAGES_TEXT };

/** Texts of one language, by code ("c.save") and by whole English phrase ("Save"). */
function inLanguage(index: 0 | 1 | 2): Record<string, string> {
  const byCode = Object.fromEntries(Object.entries(ALL).map(([code, words]) => [code, words[index]]));
  if (index === 0) return byCode; // an English phrase is its own text
  return {
    ...Object.fromEntries(Object.values(COMMON_TEXT).map((words) => [words[0], words[index]])),
    ...Object.fromEntries(Object.entries({ ...PUBLIC_INDICATORS, ...PHRASES, ...OFFICIAL_DATA }).map(([english, words]) => [english, words[index - 1]])),
    ...byCode,
  };
}

export const TEXT = { en: inLanguage(0), pt: inLanguage(1), tet: inLanguage(2) };
