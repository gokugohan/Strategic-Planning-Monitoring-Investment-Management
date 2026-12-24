/*
 * Text of the public dashboard in the three languages of the portal. Typed so
 * every language has every key. The Tetum wording should be reviewed by a
 * native speaker before go-live.
 */

import { useI18n, type Locale } from "@/lib/i18n";
import type { PublicReference } from "@/lib/references";

const en = {
  projects: "Investment projects",
  projectsText: "Projects the Government has approved and published.",
  searchProjects: "Search projects",
  noProjects: "No projects have been published yet.",
  noProjectsMatch: "No projects match this search.",
  publishedOn: "Published on",
  title: "Development results",
  subtitle: "Progress of Timor-Leste's national development indicators, from the official data of line ministries.",
  staffLogin: "Staff login",
  language: "Language",
  indicators: "Indicators",
  withData: "with data",
  "status.achieved": "Achieved",
  "status.on_track": "On track",
  "status.at_risk": "At risk",
  "status.off_track": "Off track",
  "status.no_target": "No target set",
  "status.no_data": "No data yet",
  framework: "Framework",
  sector: "Sector",
  status: "Status",
  allFrameworks: "All frameworks",
  allSectors: "All sectors",
  allStatuses: "All statuses",
  search: "Search indicators",
  latest: "Latest",
  baseline: "Baseline",
  target: "Target",
  achievement: "Achievement",
  expected: "Expected by now",
  yearlyTargets: "Targets by year",
  trend: "Values over time",
  breakdown: "Latest breakdown",
  group: "Group",
  period: "Period",
  value: "Value",
  ministry: "Responsible ministry",
  formula: "How it is calculated",
  downloadCsv: "Download data (CSV)",
  openData: "Open data",
  openDataText: "All published figures can be downloaded for reuse:",
  methodTitle: "How the status is decided",
  method:
    "Achievement is how far the latest figure has moved from the baseline toward the target of its year, or the next one. It is compared with how much of the time from the baseline year to the target year has passed: at that pace or within 10 points of it is on track, within 25 points is at risk, further behind is off track.",
  checked: "Only figures from reporting periods that have been checked and locked are shown.",
  hidden: "Hidden",
  totalsHidden: "The figures are too small to publish.",
  hiddenNote: "Numbers of fewer than {n} people, and groups from which they could be calculated, are hidden to protect people.",
  noneMatch: "No indicators match these filters.",
  nonePublished: "No indicators have been published yet.",
  back: "All indicators",
  notFound: "This indicator is not published.",
  loadError: "The data could not be loaded. Please try again later.",
  dataAsOf: "Data as of",
  chart: "Chart",
  ofTarget: "of the way to the target",
} as const;

type Key = keyof typeof en;

const pt: Record<Key, string> = {
  projects: "Projetos de investimento",
  projectsText: "Projetos que o Governo aprovou e publicou.",
  searchProjects: "Pesquisar projetos",
  noProjects: "Ainda não foram publicados projetos.",
  noProjectsMatch: "Nenhum projeto corresponde a esta pesquisa.",
  publishedOn: "Publicado em",
  title: "Resultados do desenvolvimento",
  subtitle: "Progresso dos indicadores nacionais de desenvolvimento de Timor-Leste, com dados oficiais dos ministérios.",
  staffLogin: "Acesso de funcionários",
  language: "Língua",
  indicators: "Indicadores",
  withData: "com dados",
  "status.achieved": "Alcançado",
  "status.on_track": "No bom caminho",
  "status.at_risk": "Em risco",
  "status.off_track": "Atrasado",
  "status.no_target": "Sem meta definida",
  "status.no_data": "Ainda sem dados",
  framework: "Quadro",
  sector: "Setor",
  status: "Estado",
  allFrameworks: "Todos os quadros",
  allSectors: "Todos os setores",
  allStatuses: "Todos os estados",
  search: "Pesquisar indicadores",
  latest: "Último valor",
  baseline: "Linha de base",
  target: "Meta",
  achievement: "Realização",
  expected: "Esperado até agora",
  yearlyTargets: "Metas por ano",
  trend: "Valores ao longo do tempo",
  breakdown: "Desagregação mais recente",
  group: "Grupo",
  period: "Período",
  value: "Valor",
  ministry: "Ministério responsável",
  formula: "Como é calculado",
  downloadCsv: "Descarregar dados (CSV)",
  openData: "Dados abertos",
  openDataText: "Todos os números publicados podem ser descarregados para reutilização:",
  methodTitle: "Como o estado é definido",
  method:
    "A realização mostra quanto o último valor avançou da linha de base em direção à meta do seu ano, ou à seguinte. É comparada com a parte do tempo já decorrida entre o ano de base e o ano da meta: a esse ritmo ou a menos de 10 pontos está no bom caminho, a menos de 25 pontos está em risco, mais atrás está atrasado.",
  checked: "Só são mostrados números de períodos de relatório já verificados e fechados.",
  hidden: "Oculto",
  totalsHidden: "Os números são demasiado pequenos para publicar.",
  hiddenNote: "Números inferiores a {n} pessoas, e grupos que permitiriam calculá-los, são ocultados para proteger as pessoas.",
  noneMatch: "Nenhum indicador corresponde a estes filtros.",
  nonePublished: "Ainda não foram publicados indicadores.",
  back: "Todos os indicadores",
  notFound: "Este indicador não está publicado.",
  loadError: "Não foi possível carregar os dados. Tente novamente mais tarde.",
  dataAsOf: "Dados de",
  chart: "Gráfico",
  ofTarget: "do caminho até à meta",
};

const tet: Record<Key, string> = {
  projects: "Projetu investimentu",
  projectsText: "Projetu sira ne'ebé Governu aprova no publika ona.",
  searchProjects: "Buka projetu",
  noProjects: "Seidauk publika projetu ida.",
  noProjectsMatch: "La iha projetu ne'ebé tuir buka ne'e.",
  publishedOn: "Publika iha",
  title: "Rezultadu dezenvolvimentu",
  subtitle: "Progresu indikadór dezenvolvimentu nasionál Timor-Leste nian, ho dadus ofisiál husi ministériu sira.",
  staffLogin: "Asesu ba funsionáriu",
  language: "Lian",
  indicators: "Indikadór",
  withData: "ho dadus",
  "status.achieved": "Atinji ona",
  "status.on_track": "Iha dalan loos",
  "status.at_risk": "Iha risku",
  "status.off_track": "Tarde ona",
  "status.no_target": "Seidauk iha meta",
  "status.no_data": "Seidauk iha dadus",
  framework: "Kuadru",
  sector: "Setór",
  status: "Estadu",
  allFrameworks: "Kuadru hotu",
  allSectors: "Setór hotu",
  allStatuses: "Estadu hotu",
  search: "Buka indikadór",
  latest: "Valór ikus",
  baseline: "Liña baze",
  target: "Meta",
  achievement: "Realizasaun",
  expected: "Espera to'o agora",
  yearlyTargets: "Meta tuir tinan",
  trend: "Valór tuir tempu",
  breakdown: "Dezagregasaun ikus",
  group: "Grupu",
  period: "Períodu",
  value: "Valór",
  ministry: "Ministériu responsavel",
  formula: "Oinsá kalkula",
  downloadCsv: "Hasai dadus (CSV)",
  openData: "Dadus nakloke",
  openDataText: "Ema hotu bele hasai númeru hotu ne'ebé publika ona atu uza fali:",
  methodTitle: "Oinsá determina estadu",
  method:
    "Realizasaun hatudu valór ikus la'o ona hira husi liña baze ba meta tinan ne'e nian, ka meta tuirmai. Ida-ne'e kompara ho tempu ne'ebé liu ona husi tinan baze to'o tinan meta: tuir ritmu ne'e ka kuran pontu 10 mak iha dalan loos, kuran pontu 25 mak iha risku, kuran liu mak tarde ona.",
  checked: "Hatudu de'it númeru husi períodu relatóriu ne'ebé verifika no taka ona.",
  hidden: "Subar",
  totalsHidden: "Númeru sira ki'ik liu atu publika.",
  hiddenNote: "Númeru ne'ebé menus husi ema {n}, no grupu ne'ebé bele uza atu kalkula, subar hela atu proteje ema.",
  noneMatch: "Laiha indikadór ne'ebé tuir filtru sira-ne'e.",
  nonePublished: "Seidauk publika indikadór ida.",
  back: "Indikadór hotu",
  notFound: "Indikadór ne'e seidauk publika.",
  loadError: "La konsege foti dadus. Favór koko fali depois.",
  dataAsOf: "Dadus husi",
  chart: "Gráfiku",
  ofTarget: "husi dalan ba meta",
};

const TEXT: Record<Locale, Record<Key, string>> = { en, pt, tet };

export type Status = "achieved" | "on_track" | "at_risk" | "off_track" | "no_target" | "no_data";

/** Status colours from the fixed status palette; never the only cue (icon and label go with them). */
export const STATUS_STYLE: Record<Status, { color: string; icon: string }> = {
  achieved: { color: "#0aac23", icon: "bi-check-circle-fill" },
  on_track: { color: "#0aac23", icon: "bi-arrow-right-circle-fill" },
  at_risk: { color: "#fbb315", icon: "bi-exclamation-triangle-fill" },
  off_track: { color: "#dc3c3d", icon: "bi-x-circle-fill" },
  no_target: { color: "var(--bs-secondary-color)", icon: "bi-dash-circle" },
  no_data: { color: "var(--bs-secondary-color)", icon: "bi-dash-circle" },
};

export const STATUS_ORDER: Status[] = ["achieved", "on_track", "at_risk", "off_track", "no_target", "no_data"];

export function usePublicText() {
  const { locale } = useI18n();
  return (key: Key) => TEXT[locale][key];
}

export interface PublicIndicator {
  code: string;
  name: string;
  description: string;
  unit: string;
  frequency: string;
  direction: string;
  ministry: string;
  sector: string | null;
  sector_id: number | null;
  framework: string | null;
  framework_code: string | null;
  goal: string | null;
  programme: string | null;
  baseline: number | null;
  baseline_year: number | null;
  target: number | null;
  target_year: number | null;
  /** The target above is that of the latest value's year; this is the last one. */
  final_target: number | null;
  final_target_year: number | null;
  yearly_targets: string;
  latest: number | null;
  latest_period: string | null;
  /** Some totals are too small to publish. */
  totals_hidden: boolean;
  achievement: number | null;
  expected: number | null;
  status: Status;
  series: { period: string; year: number; quarter: number | null; value: number }[];
}

export interface PublicDashboard {
  generated: string;
  small_group_threshold: number;
  frameworks: { code: string; label: string; count: number }[];
  sectors: { id: number; name: string; count: number }[];
  summary: { indicators: number; with_data: number; by_status: Partial<Record<Status, number>> };
  indicators: PublicIndicator[];
  references: PublicReference[];
}

export interface PublicIndicatorDetail extends PublicIndicator {
  formula: string;
  small_group_threshold: number;
  breakdowns: { dimension: string; label: string; period: string; rows: { category: string; value: number | null }[] }[];
  references: PublicReference[];
}

export function fmt(value: number | null | undefined, locale: Locale) {
  if (value === null || value === undefined) return "—";
  return value.toLocaleString(locale === "en" ? "en-GB" : "pt-PT", { maximumFractionDigits: 2 });
}
