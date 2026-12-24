"use client";

import { useEffect, useState } from "react";

import { useI18n, type Locale } from "@/lib/i18n";

// Browsers do not know the names of days and months in Tetum.
const TETUM = {
  days: ["Domingu", "Segunda", "Tersa", "Kuarta", "Kinta", "Sesta", "Sábadu"],
  months: ["Janeiru", "Fevereiru", "Marsu", "Abríl", "Maiu", "Juñu", "Jullu", "Agostu", "Setembru", "Outubru", "Novembru", "Dezembru"],
};

function today(now: Date, locale: Locale): string {
  const full = { weekday: "long", day: "numeric", month: "long", year: "numeric" } as const;
  if (locale !== "tet") return now.toLocaleDateString(locale === "pt" ? "pt-PT" : "en-GB", { ...full, timeZone: "Asia/Dili" });
  const there = new Date(now.getTime() + 9 * 3600_000); // Timor-Leste is always 9 hours ahead of UTC
  return `${TETUM.days[there.getUTCDay()]}, ${there.getUTCDate()} ${TETUM.months[there.getUTCMonth()]} ${there.getUTCFullYear()}`;
}

/** The date and time in Timor-Leste, wherever the visitor is. */
export function Clock() {
  const { locale } = useI18n();
  const [now, setNow] = useState<Date | null>(null); // only known in the browser

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    const tick = () => {
      setNow(new Date());
      timer = setTimeout(tick, 60_000 - (Date.now() % 60_000)); // when the next minute begins
    };
    tick();
    return () => clearTimeout(timer);
  }, []);

  if (!now) return null;
  const time = now.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Dili" });
  return (
    <time dateTime={now.toISOString()}>
      {today(now, locale)} · {time} (Díli)
    </time>
  );
}
