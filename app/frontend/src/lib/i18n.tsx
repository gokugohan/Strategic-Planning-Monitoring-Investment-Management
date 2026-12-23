"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type MutableRefObject,
  type ReactNode,
} from "react";

import { COLLECT_TEXT } from "./collectText";
import { PROPOSAL_TEXT } from "./proposalText";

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
    ...PROPOSAL_TEXT.en,
    ...COLLECT_TEXT.en,
    "notifications.title": "Notifications",
    "notifications.markAllRead": "Mark all as read",
    "notifications.empty": "No notifications.",
    "notifications.new": "new",
    "notifications.markRead": "Mark as read",
    "notifications.failed": "The notifications could not be loaded.",
    "app.name": "SPIMIS",
    "app.tagline": "Strategic Planning, Monitoring & Investment Management",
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
    "map.title": "Project Map",
    "map.empty": "No geo-tagged projects yet.",
    "flow.title": "Project lifecycle",
    "flow.soon": "soon",
    "actions.title": "Needs action",
    "actions.none": "You're all caught up — nothing needs action.",
    "common.loading": "Loading…",
    "mfa.codeTitle": "Two-factor authentication",
    "mfa.codeHelp": "Enter the 6-digit code from your authenticator app.",
    "mfa.codeLabel": "Authentication code",
    "mfa.useRecovery": "Lost your device? Use a recovery code",
    "mfa.useApp": "Use a code from the authenticator app",
    "mfa.recoveryLabel": "Recovery code",
    "mfa.verify": "Verify",
    "mfa.back": "Back to sign in",
    "mfa.invalidCode": "Invalid or already used code.",
    "mfa.expired": "Your sign-in step has expired. Please sign in again.",
    "mfa.setupTitle": "Set up two-factor authentication",
    "mfa.setupRequired": "Your role requires two-factor authentication. Set it up now to continue.",
    "mfa.setupStep1": "Scan this QR code with an authenticator app (Google Authenticator, Microsoft Authenticator, FreeOTP…).",
    "mfa.setupManual": "Can't scan? Enter this key manually:",
    "mfa.setupStep2": "Enter the 6-digit code the app shows to confirm.",
    "mfa.enable": "Confirm and enable",
    "mfa.codesTitle": "Save your recovery codes",
    "mfa.codesHelp": "Each code works once if you lose your device. Store them somewhere safe: they will not be shown again.",
    "mfa.codesCopy": "Copy codes",
    "mfa.codesCopied": "Copied",
    "mfa.codesDownload": "Download",
    "mfa.codesDone": "I have saved my codes",
    "mfa.lowCodes": "You have few recovery codes left. Generate new ones from your account page.",
    "mfa.statusOn": "Two-factor authentication is on.",
    "mfa.statusOff": "Two-factor authentication is off.",
    "mfa.mandatory": "Required for your role.",
    "mfa.turnOn": "Turn on two-factor authentication",
    "mfa.turnOff": "Turn off",
    "mfa.newCodes": "Generate new recovery codes",
    "mfa.password": "Current password",
    "login.locked": "Too many failed attempts. Try again later.",
    "login.country": "República Democrática de Timor-Leste",
    "login.banner": "Official information system of the Government of Timor-Leste",
    "login.language": "Language",
    "login.heading": "Sign in",
    "login.subheading": "Use the account given to you by your ministry.",
    "login.show": "Show",
    "login.hide": "Hide",
    "login.showPassword": "Show password",
    "login.hidePassword": "Hide password",
    "login.capsLock": "Caps Lock is on.",
    "login.forgot": "Forgot your password?",
    "login.forgotHelp": "Contact your system administrator",
    "login.mfaNote": "You may be asked for a code from your authenticator app.",
    "login.warningTitle": "Authorised use only",
    "login.warning": "This system is for authorised government users. Sign-ins and changes are recorded and may be audited.",
    "login.public": "View the public development results",
    "login.publicHelp": "No sign-in needed.",
    "login.planTitle": "Plan",
    "login.plan": "Strategic goals, programmes and indicators across the SDP, MTP, SDGs and ASEAN commitments.",
    "login.investTitle": "Invest",
    "login.invest": "Project proposals, appraisal and budget allocation.",
    "login.monitorTitle": "Monitor",
    "login.monitor": "Results, data collection and reporting for every ministry.",
    "login.maintenance": "The system is under maintenance. Some functions may be unavailable.",
    "login.rights": "All rights reserved.",
  },
  pt: {
    ...PROPOSAL_TEXT.pt,
    ...COLLECT_TEXT.pt,
    "notifications.title": "Notificações",
    "notifications.markAllRead": "Marcar todas como lidas",
    "notifications.empty": "Não há notificações.",
    "notifications.new": "nova",
    "notifications.markRead": "Marcar como lida",
    "notifications.failed": "Não foi possível carregar as notificações.",
    "login.title": "Iniciar sessão no SPIMIS",
    "login.email": "Endereço de email",
    "login.password": "Palavra-passe",
    "login.submit": "Entrar",
    "login.error": "Email ou palavra-passe inválidos.",
    "login.locked": "Demasiadas tentativas falhadas. Tente mais tarde.",
    "common.loading": "A carregar…",
    "mfa.back": "Voltar ao início de sessão",
    "login.country": "República Democrática de Timor-Leste",
    "login.banner": "Sistema de informação oficial do Governo de Timor-Leste",
    "login.language": "Língua",
    "login.heading": "Iniciar sessão",
    "login.subheading": "Utilize a conta atribuída pelo seu ministério.",
    "login.show": "Mostrar",
    "login.hide": "Ocultar",
    "login.showPassword": "Mostrar palavra-passe",
    "login.hidePassword": "Ocultar palavra-passe",
    "login.capsLock": "O Caps Lock está ativo.",
    "login.forgot": "Esqueceu a palavra-passe?",
    "login.forgotHelp": "Contacte o administrador do sistema",
    "login.mfaNote": "Poderá ser pedido um código da sua aplicação de autenticação.",
    "login.warningTitle": "Apenas para uso autorizado",
    "login.warning": "Este sistema destina-se a utilizadores autorizados do Governo. Os acessos e as alterações são registados e podem ser auditados.",
    "login.public": "Ver os resultados públicos do desenvolvimento",
    "login.publicHelp": "Não é necessário iniciar sessão.",
    "login.planTitle": "Planear",
    "login.plan": "Objetivos estratégicos, programas e indicadores do PED, PMP, ODS e compromissos da ASEAN.",
    "login.investTitle": "Investir",
    "login.invest": "Propostas de projeto, avaliação e alocação orçamental.",
    "login.monitorTitle": "Monitorizar",
    "login.monitor": "Resultados, recolha de dados e relatórios de todos os ministérios.",
    "login.maintenance": "O sistema está em manutenção. Algumas funções podem não estar disponíveis.",
    "login.rights": "Todos os direitos reservados.",
  },
  tet: {
    ...PROPOSAL_TEXT.tet,
    ...COLLECT_TEXT.tet,
    "notifications.title": "Notifikasaun",
    "notifications.markAllRead": "Marka hotu hanesan lee ona",
    "notifications.empty": "Laiha notifikasaun.",
    "notifications.new": "foun",
    "notifications.markRead": "Marka hanesan lee ona",
    "notifications.failed": "La konsege hatama notifikasaun sira.",
    "login.title": "Tama ba SPIMIS",
    "login.email": "Enderesu email",
    "login.password": "Liafuan-pasee",
    "login.submit": "Tama",
    "login.error": "Email ka liafuan-pasee la loos.",
    "login.locked": "Koko sala barak liu. Favór koko fali depois.",
    "common.loading": "Hein uitoan…",
    "mfa.back": "Fila fali ba tama",
    "login.country": "República Democrática de Timor-Leste",
    "login.banner": "Sistema informasaun ofisiál Governu Timor-Leste nian",
    "login.language": "Lian",
    "login.heading": "Tama",
    "login.subheading": "Uza konta ne'ebé ita-nia ministériu fó.",
    "login.show": "Hatudu",
    "login.hide": "Subar",
    "login.showPassword": "Hatudu liafuan-pasee",
    "login.hidePassword": "Subar liafuan-pasee",
    "login.capsLock": "Caps Lock ativu hela.",
    "login.forgot": "Haluha ona liafuan-pasee?",
    "login.forgotHelp": "Kontaktu administradór sistema",
    "login.mfaNote": "Bele husu kódigu husi ita-nia aplikasaun autentikadór.",
    "login.warningTitle": "Uza de'it ho autorizasaun",
    "login.warning": "Sistema ne'e ba uzuáriu governu ne'ebé iha autorizasaun. Tama no mudansa hotu rejista no bele audita.",
    "login.public": "Haree rezultadu dezenvolvimentu públiku",
    "login.publicHelp": "La presiza tama.",
    "login.planTitle": "Planu",
    "login.plan": "Objetivu estratéjiku, programa no indikadór husi PED, PMP, ODS no kompromisu ASEAN.",
    "login.investTitle": "Investe",
    "login.invest": "Proposta projetu, avaliasaun no alokasaun orsamentu.",
    "login.monitorTitle": "Monitoriza",
    "login.monitor": "Rezultadu, rekolla dadus no relatóriu ba ministériu hotu.",
    "login.maintenance": "Sistema iha manutensaun. Funsaun balun bele la funsiona.",
    "login.rights": "Direitu hotu reservadu.",
  },
};

interface I18nState {
  locale: Locale;
  setLocale: (l: Locale) => void;
  /** Use the language of the person's account; not a new choice to save. */
  applyLocale: (l: Locale) => void;
  /** True while a language chosen here is not yet saved to an account. */
  unsavedChoice: MutableRefObject<boolean>;
  /** Text for ``key``; ``{name}`` parts are filled from ``vars``. */
  t: (key: string, vars?: Record<string, string | number>) => string;
}

const I18nContext = createContext<I18nState | undefined>(undefined);

const LOCALE_KEY = "spimis_locale";

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>("en");
  // Remember the language between visits (read after mount, so the server
  // render and the first client render agree).
  useEffect(() => {
    const saved = window.localStorage.getItem(LOCALE_KEY);
    if (saved && LOCALES.some((l) => l.code === saved)) {
      setLocaleState(saved as Locale);
      document.documentElement.lang = saved;
    }
  }, []);
  const unsavedChoice = useRef(false);
  const applyLocale = useCallback((l: Locale) => {
    setLocaleState(l);
    window.localStorage.setItem(LOCALE_KEY, l);
    document.documentElement.lang = l;
  }, []);
  const setLocale = useCallback(
    (l: Locale) => {
      unsavedChoice.current = true;
      applyLocale(l);
    },
    [applyLocale],
  );
  const t = useCallback(
    (key: string, vars?: Record<string, string | number>) => {
      const text = messages[locale][key] ?? messages.en[key] ?? key;
      return vars ? text.replace(/\{(\w+)\}/g, (m, name) => String(vars[name] ?? m)) : text;
    },
    [locale],
  );
  return (
    <I18nContext.Provider value={{ locale, setLocale, applyLocale, unsavedChoice, t }}>
      {children}
    </I18nContext.Provider>
  );
}

/** Day/month/year, the order used in Timor-Leste, whatever the browser's language. */
export function formatDate(value: string): string {
  return new Date(value).toLocaleDateString("en-GB");
}

export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used within I18nProvider");
  return ctx;
}
