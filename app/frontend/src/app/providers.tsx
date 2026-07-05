"use client";

import type { ReactNode } from "react";

import { AuthProvider } from "@/lib/auth";
import { I18nProvider } from "@/lib/i18n";
import { SettingsProvider } from "@/lib/settings";

import { ThemeProvider } from "next-themes";

export function Providers({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider attribute="data-bs-theme" defaultTheme="system" enableSystem>
      <I18nProvider>
        <SettingsProvider>
          <AuthProvider>{children}</AuthProvider>
        </SettingsProvider>
      </I18nProvider>
    </ThemeProvider>
  );
}
