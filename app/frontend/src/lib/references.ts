/** A published document that official figures were taken from. */
export interface Source {
  id: string;
  title: string;
  publisher: string;
  published: string;
  url: string;
  status: "final" | "preliminary" | "part_year" | "projection" | "international";
}

/** A document with the place in it. */
export interface Reference extends Source {
  page?: number;
  locator?: string;
  year?: number;
}

/** A document of the public pages, once with all its places. */
export interface PublicReference extends Source {
  places: (string | number)[];
}

export const withPlaces = (list: PublicReference[]): Reference[] =>
  list.map(({ places, ...source }) => ({ ...source, locator: places.join("; ") }));

export const SOURCE_STATUS: Record<Source["status"], string> = {
  final: "Final",
  preliminary: "Preliminary",
  part_year: "Part of the year",
  projection: "Projection",
  international: "International estimate",
};

/** The address of the document; a PDF opens at the page. */
export function sourceAddress({ url, page, locator }: { url: string; page?: number; locator?: string }): string {
  const at = page ?? Number(locator?.match(/^pages? (\d+)/)?.[1] ?? 0);
  return at && url.endsWith(".pdf") ? `${url}#page=${at}` : url;
}

/** "2024", "Jun 2024" or "27 Aug 2026", as exact as the source gives it. */
export function sourceDate(iso: string): string {
  if (iso.length < 7) return iso;
  const day = iso.length === 10;
  return new Date(`${day ? iso : `${iso}-01`}T00:00:00`).toLocaleDateString("en-GB", {
    day: day ? "2-digit" : undefined,
    month: "short",
    year: "numeric",
  });
}
