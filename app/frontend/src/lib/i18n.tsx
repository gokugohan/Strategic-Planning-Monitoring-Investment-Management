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
import { TEXT } from "./text";

// Texts in English, Portuguese and Tetum (Unified Spec §9.5). New texts go in
// lib/text, where the type requires all three languages.

export type Locale = "en" | "pt" | "tet";

export const LOCALES: { code: Locale; label: string }[] = [
  { code: "en", label: "English" },
  { code: "pt", label: "Português" },
  { code: "tet", label: "Tetun" },
];

type Dict = Record<string, string>;

export const messages: Record<Locale, Dict> = {
  en: {
    ...PROPOSAL_TEXT.en,
    ...COLLECT_TEXT.en,
    ...TEXT.en,
    "notifications.title": "Notifications",
    "notifications.markAllRead": "Mark all as read",
    "notifications.empty": "No notifications.",
    "notifications.new": "new",
    "notifications.markRead": "Mark as read",
    "notifications.open": "Open",
    "notifications.failed": "The notifications could not be loaded.",
    "app.name": "SPIMIS",
    "login.title": "Sign in to SPIMIS",
    "login.email": "Email",
    "login.password": "Password",
    "login.submit": "Sign in",
    "login.error": "Invalid email or password.",
    "common.loading": "Loading…",
    "mfa.back": "Back to sign in",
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
    ...TEXT.pt,
    "notifications.title": "Notificações",
    "notifications.markAllRead": "Marcar todas como lidas",
    "notifications.empty": "Não há notificações.",
    "notifications.new": "nova",
    "notifications.markRead": "Marcar como lida",
    "notifications.open": "Abrir",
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
    ...TEXT.tet,
    "notifications.title": "Notifikasaun",
    "notifications.markAllRead": "Marka hotu hanesan lee ona",
    "notifications.empty": "Laiha notifikasaun.",
    "notifications.new": "foun",
    "notifications.markRead": "Marka hanesan lee ona",
    "notifications.open": "Loke",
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

/** A message of the server in the language of the page, if we have its words. */
export function serverText(message: string): string {
  return messages[document.documentElement.lang as Locale]?.[message] ?? message;
}

interface I18nState {
  locale: Locale;
  setLocale: (l: Locale) => void;
  /** Use the language of the person's account; not a new choice to save. */
  applyLocale: (l: Locale) => void;
  /** True while a language chosen here is not yet saved to an account. */
  unsavedChoice: MutableRefObject<boolean>;
  /** Text for ``key``; ``{name}`` parts are filled from ``vars``. */
  t: (key: string, vars?: Record<string, string | number | null | undefined>) => string;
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
    (key: string, vars?: Record<string, string | number | null | undefined>) => {
      const text = messages[locale][key] ?? messages.en[key] ?? key;
      return vars ? text.replace(/\{(\w+)\}/g, (m, name) => name in vars ? String(vars[name] ?? "—") : m) : text;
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
