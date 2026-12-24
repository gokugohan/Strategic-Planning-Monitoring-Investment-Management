import type { PublicIndicator } from "@/lib/publicText";

/** Shown first on the public page, in this order, as far as they are published. */
const KEY_FIGURES = [
  "TL-POP-PROJECTION",
  "TL-GDP-NONOIL",
  "TL-ELECTRICITY",
  "TL-WATER",
  "TL-PRIMARY-COMPLETION",
  "TL-MATERNAL-MORTALITY",
];

/** An indicator belongs to the sector of its ministry. These are about something else. */
const OTHER_TOPIC: Record<string, string> = {
  "TL-POPULATION": "Population",
  "TL-POP-PROJECTION": "Population",
  "TL-FDI": "Economy & Finance",
  "TL-UNEMPLOYMENT": "Economy & Finance",
};

const ORDER = ["Population", "Economy & Finance", "Health", "Education", "Infrastructure"];
const LAST = "Other topics";

const topicOf = (i: PublicIndicator): string => OTHER_TOPIC[i.code] ?? i.sector ?? LAST;

/** The indicators under their topics; the topics people look for most come first. */
export function byTopic(indicators: PublicIndicator[]): [topic: string, indicators: PublicIndicator[]][] {
  const topics = new Map<string, PublicIndicator[]>();
  for (const i of indicators) topics.set(topicOf(i), [...(topics.get(topicOf(i)) ?? []), i]);
  const place = (topic: string) => (topic === LAST ? 99 : (ORDER.indexOf(topic) + 98) % 98);
  return [...topics].sort(([a], [b]) => place(a) - place(b) || a.localeCompare(b));
}

/** Six figures for the top of the page. A system with other indicators shows the
 * first of each topic instead. */
export function keyFigures(indicators: PublicIndicator[]): PublicIndicator[] {
  const withData = indicators.filter((i) => i.latest !== null);
  const chosen = KEY_FIGURES.flatMap((code) => withData.find((i) => i.code === code) ?? []);
  return (chosen.length >= 3 ? chosen : byTopic(withData).map(([, list]) => list[0])).slice(0, 6);
}
