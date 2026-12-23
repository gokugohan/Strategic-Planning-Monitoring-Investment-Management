"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { apiFetch } from "./api";

export interface SystemSettings {
  portal_name: string;
  portal_short_name: string;
  portal_tagline: string;
  institution: string;
  logo: string | null;
  favicon: string | null;
  support_email: string | null;
  maintenance_mode: boolean;
  review_indicator_data: boolean;
  /** Public data hides numbers of people below this. */
  small_group_threshold: number;
}

const DEFAULTS: SystemSettings = {
  portal_name: "Strategic Planning and Investment Management Information System",
  portal_short_name: "SPIMIS",
  portal_tagline: "Empowering National Development",
  institution: "Ministério do Planeamento e Investimento Estratégico",
  logo: null,
  favicon: null,
  support_email: null,
  maintenance_mode: false,
  review_indicator_data: true,
  small_group_threshold: 5,
};

interface SettingsContextType {
  settings: SystemSettings;
  reloadSettings: () => Promise<void>;
}

const SettingsContext = createContext<SettingsContextType | undefined>(undefined);

export function SettingsProvider({ children }: { children: React.ReactNode }) {
  const [settings, setSettings] = useState<SystemSettings | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchSettings = async () => {
    try {
      const data = await apiFetch<SystemSettings>("/api/portal/settings/public/");
      setSettings(data);
    } catch (err) {
      console.error("Failed to load system settings:", err);
      // Fallback defaults if API fails
      setSettings((s) => s ?? DEFAULTS);
    }
  };

  useEffect(() => {
    fetchSettings();
    // On a very weak connection, start with the defaults; the answer replaces them.
    const timer = setTimeout(() => setSettings((s) => s ?? DEFAULTS), 5000);
    return () => clearTimeout(timer);
  }, []);

  if (!settings) {
    // Shown before the language is known, so it has no visible words.
    return (
      <div className="min-vh-100 d-flex align-items-center justify-content-center bg-body">
        <div className="spinner-border text-primary" role="status">
          <span className="visually-hidden">Loading / A carregar / Karrega hela</span>
        </div>
      </div>
    );
  }

  return (
    <SettingsContext.Provider value={{ settings, reloadSettings: fetchSettings }}>
      {children}
    </SettingsContext.Provider>
  );
}

export function useSettings() {
  const context = useContext(SettingsContext);
  if (context === undefined) {
    throw new Error("useSettings must be used within a SettingsProvider");
  }
  return context;
}
