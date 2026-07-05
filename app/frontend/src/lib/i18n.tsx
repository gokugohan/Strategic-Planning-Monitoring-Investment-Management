"use client";

import {
  createContext,
  useCallback,
  useContext,
  useState,
  type ReactNode,
} from "react";

// Lightweight i18n scaffold for EN / PT / Tetum (Unified Spec §9.5).
// English is filled; pt/tet fall back to English until translated. This is
// intentionally minimal — swap for next-intl when locale routing is needed.

export type Locale = "en" | "pt" | "tet";

export const LOCALES: { code: Locale; label: string }[] = [
  { code: "en", label: "English" },
  { code: "pt", label: "Português" },
  { code: "tet", label: "Tetun" },
];

type Dict = Record<string, string>;

const messages: Record<Locale, Dict> = {
  en: {
    "app.name": "SPIMIS",
    "app.tagline": "Strategic Planning, Monitoring & Investment Management",
    "nav.dashboard": "Dashboard",
    "nav.planning": "Strategic Planning",
    "nav.indicators": "Indicators",
    "nav.proposals": "Project Proposals",
    "nav.budget": "Budget",
    "nav.me": "M&E",
    "nav.reports": "Reports",
    "nav.documents": "Documents",
    "nav.map": "Map",
    "nav.notifications": "Notifications",
    "nav.collect": "Collect (offline)",
    "nav.adminUsers": "Users",
    "nav.adminReference": "Reference Data",
    "nav.adminWorkflows": "Workflows",
    "admin.section": "Administration",
    "nav.signOut": "Sign out",
    "login.title": "Sign in to SPIMIS",
    "login.email": "Email",
    "login.password": "Password",
    "login.submit": "Sign in",
    "login.error": "Invalid email or password.",
    "dashboard.welcome": "Welcome",
    "dashboard.ministry": "Ministry",
    "dashboard.roles": "Roles",
    "dashboard.scope": "Data scope",
    "dashboard.scope.national": "National (all ministries)",
    "dashboard.scope.ministry": "Ministry-restricted",
    "dashboard.stats.goals": "Strategic goals",
    "dashboard.stats.indicators": "Indicators",
    "dashboard.stats.proposals": "Proposals",
    "dashboard.stats.allocations": "Budget allocations",
    "dashboard.budget.title": "Budget execution",
    "dashboard.budget.allocated": "Allocated",
    "dashboard.budget.spent": "Spent",
    "dashboard.proposalsByState": "Proposals by status",
    "dashboard.goalsByFramework": "Goals by framework",
    "dashboard.none": "No data yet.",
    "planning.title": "Strategic Goals",
    "planning.new": "New strategic goal",
    "planning.field.title": "Title",
    "planning.field.framework": "Framework",
    "planning.field.ministry": "Ministry",
    "planning.field.status": "Status",
    "planning.field.targetYear": "Target year",
    "planning.create": "Create",
    "planning.empty": "No strategic goals yet.",
    "indicators.title": "Indicators",
    "indicators.new": "New indicator",
    "indicators.field.code": "Code",
    "indicators.field.name": "Name",
    "indicators.field.unit": "Unit",
    "indicators.field.frequency": "Frequency",
    "indicators.field.direction": "Direction",
    "indicators.field.ministry": "Ministry",
    "indicators.field.goal": "Strategic goal",
    "indicators.field.baseline": "Baseline",
    "indicators.field.target": "Target",
    "indicators.field.disaggregation": "Disaggregation",
    "indicators.create": "Create",
    "indicators.empty": "No indicators yet.",
    "proposals.title": "Project Proposals",
    "proposals.new": "New proposal",
    "proposals.field.code": "Code",
    "proposals.field.title": "Title",
    "proposals.field.ministry": "Ministry",
    "proposals.field.municipality": "Municipality",
    "proposals.field.cost": "Estimated cost",
    "proposals.field.priority": "Priority (0–100)",
    "proposals.field.description": "Description",
    "proposals.field.status": "Status",
    "proposals.field.actions": "Actions",
    "proposals.create": "Create",
    "proposals.empty": "No project proposals yet.",
    "budget.title": "Budget Allocations",
    "budget.new": "New allocation",
    "budget.field.title": "Title",
    "budget.field.ministry": "Ministry",
    "budget.field.fiscalYear": "Fiscal year",
    "budget.field.amount": "Amount",
    "budget.field.source": "Funding source",
    "budget.field.proposal": "Proposal",
    "budget.field.execution": "Execution",
    "budget.field.actions": "Actions",
    "budget.create": "Create",
    "budget.empty": "No budget allocations yet.",
    "budget.recordExpense": "Record expense",
    "budget.expense.amount": "Amount",
    "budget.expense.date": "Date",
    "budget.expense.description": "Description",
    "budget.expense.save": "Save expense",
    "me.title": "Monitoring & Evaluation",
    "me.indicator": "Indicator",
    "me.baseline": "Baseline",
    "me.target": "Target",
    "me.latest": "Latest",
    "me.progress": "Progress",
    "me.record": "Record value",
    "me.field.year": "Year",
    "me.field.quarter": "Quarter",
    "me.field.dimension": "Disaggregation",
    "me.field.category": "Category",
    "me.field.value": "Value",
    "me.empty": "No indicators to track yet.",
    "reports.title": "Reports",
    "reports.empty": "No reports available.",
    "reports.download": "Download",
    "documents.title": "Documents",
    "documents.upload": "Upload document",
    "documents.field.title": "Title",
    "documents.field.category": "Category",
    "documents.field.ministry": "Ministry",
    "documents.field.file": "File",
    "documents.field.versions": "Versions",
    "documents.download": "Download",
    "documents.newVersion": "New version",
    "documents.empty": "No documents yet.",
    "notifications.title": "Notifications",
    "notifications.markAllRead": "Mark all read",
    "notifications.empty": "No notifications.",
    "notifications.unread": "unread",
    "map.title": "Project Map",
    "map.empty": "No geo-tagged projects yet.",
    "phase.overview": "Overview",
    "phase.planning": "Planning",
    "phase.approval": "Appraisal & Approval",
    "phase.allocation": "Budget Allocation",
    "phase.implementation": "Implementation",
    "phase.monitoring": "Monitoring & Data",
    "phase.evaluation": "Evaluation & Reporting",
    "flow.title": "Project lifecycle",
    "flow.soon": "soon",
    "actions.title": "Needs action",
    "actions.none": "You're all caught up — nothing needs action.",
    "collect.title": "Offline Data Collection",
    "collect.online": "Online",
    "collect.offline": "Offline — records are queued locally",
    "collect.indicator": "Indicator",
    "collect.add": "Add to queue",
    "collect.queue": "Pending queue",
    "collect.sync": "Sync now",
    "collect.syncing": "Syncing…",
    "collect.empty": "Queue is empty.",
    "collect.refreshIndicators": "Refresh indicators",
    "common.cancel": "Cancel",
    "common.loading": "Loading…",
    "common.save": "Save",
  },
  pt: {},
  tet: {},
};

interface I18nState {
  locale: Locale;
  setLocale: (l: Locale) => void;
  t: (key: string) => string;
}

const I18nContext = createContext<I18nState | undefined>(undefined);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useState<Locale>("en");
  const t = useCallback(
    (key: string) => messages[locale][key] ?? messages.en[key] ?? key,
    [locale],
  );
  return (
    <I18nContext.Provider value={{ locale, setLocale, t }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used within I18nProvider");
  return ctx;
}
