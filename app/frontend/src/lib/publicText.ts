/*
 * Text of the public dashboard in the three languages of the portal. Typed so
 * every language has every key. The Tetum wording should be reviewed by a
 * native speaker before go-live.
 */

import { useI18n, type Locale } from "@/lib/i18n";

const en = {
  noticeTitle: "This is not an official portal of the ministry.",
  noticeText: "It is a personal project, built to understand SPIMIS.",
  projects: "Investment projects",
  projectsText: "Public investment projects that the Government has approved and published.",
  searchProjects: "Search projects",
  noProjects: "No projects have been published yet. Approved projects appear here once their public description has been checked.",
  noProjectsMatch: "No projects match this search.",
  publishedOn: "Published on",
  title: "Development results of Timor-Leste",
  subtitle: "How the country is doing in the economy, health, education and infrastructure, and how far it has come toward its targets. The figures come from ministries, the national statistics institute and international organisations.",
  staffLogin: "Staff login",
  language: "Language",
  indicators: "Indicators",
  withData: "with data",
  "status.achieved": "Achieved",
  "status.on_track": "On track",
  "status.at_risk": "At risk",
  "status.off_track": "Off track",
  "status.no_target": "No target",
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
  results: "Results",
  institution: "Ministry of Planning and Strategic Investment",
  system: "Strategic Planning and Investment Management Information System",
  menu: "Menu",
  skip: "Skip to the content",
  keyFigures: "Key figures",
  allIndicators: "Indicators by topic",
  withTarget: "{n} of {total} indicators have a target.",
  topic: "Topic",
  allTopics: "All topics",
  by: "by",
  clear: "Clear the filters",
  readAbout: "How to read these figures",
  facts: "About this indicator",
  code: "Code",
  municipality: "Municipality",
  allMinistries: "All ministries",
  about: "About the figures",
  aboutSite: "About this site",
  aboutSiteText: "This site shows the development results and the public investment projects that the ministry has chosen to publish. They come from the system in which ministries plan, budget and follow the country's development.",
  sources: "Where the figures come from",
  sourcesText: "From ministries, the national statistics institute and international organisations such as the World Bank and the United Nations. International figures are often estimates and can differ from national ones. The page of each indicator says what it measures.",
  protect: "Protecting people",
  privacy: "Privacy",
  privacyText: "You need no account, and the site has no advertising and no visitor statistics. Your browser remembers the language you chose. For security, the server keeps a technical record of each request with its network address.",
  accessibility: "Accessibility",
  accessibilityText: "The site is built to work with a keyboard, a screen reader and a small screen, following the guidelines WCAG 2.2, level AA. It has been checked with automatic tools, but not yet by an independent expert.",
  contact: "Contact",
  indicatorsCsv: "Indicators (CSV)",
  valuesCsv: "Values (CSV)",
  projectsCsv: "Projects (CSV)",
  json: "For programmers (JSON)",
} as const;

type Key = keyof typeof en;

const pt: Record<Key, string> = {
  noticeTitle: "Este não é um portal oficial do ministério.",
  noticeText: "É um projeto pessoal, criado para compreender o SPIMIS.",
  projects: "Projetos de investimento",
  projectsText: "Projetos de investimento público que o Governo aprovou e publicou.",
  searchProjects: "Pesquisar projetos",
  noProjects: "Ainda não foram publicados projetos. Os projetos aprovados aparecem aqui depois de verificada a sua descrição pública.",
  noProjectsMatch: "Nenhum projeto corresponde a esta pesquisa.",
  publishedOn: "Publicado em",
  title: "Resultados do desenvolvimento de Timor-Leste",
  subtitle: "Como está o país na economia, na saúde, na educação e nas infraestruturas, e quanto avançou em direção às metas. Os números vêm dos ministérios, do instituto nacional de estatística e de organizações internacionais.",
  staffLogin: "Acesso de funcionários",
  language: "Língua",
  indicators: "Indicadores",
  withData: "com dados",
  "status.achieved": "Alcançado",
  "status.on_track": "No bom caminho",
  "status.at_risk": "Em risco",
  "status.off_track": "Atrasado",
  "status.no_target": "Sem meta",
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
  results: "Resultados",
  institution: "Ministério do Planeamento e Investimento Estratégico",
  system: "Sistema de Informação de Planeamento Estratégico e Gestão de Investimentos",
  menu: "Menu",
  skip: "Saltar para o conteúdo",
  keyFigures: "Números principais",
  allIndicators: "Indicadores por tema",
  withTarget: "{n} de {total} indicadores têm uma meta.",
  topic: "Tema",
  allTopics: "Todos os temas",
  by: "até",
  clear: "Limpar os filtros",
  readAbout: "Como ler estes números",
  facts: "Sobre este indicador",
  code: "Código",
  municipality: "Município",
  allMinistries: "Todos os ministérios",
  about: "Sobre os números",
  aboutSite: "Sobre este sítio",
  aboutSiteText: "Este sítio mostra os resultados do desenvolvimento e os projetos de investimento público que o ministério decidiu publicar. Vêm do sistema em que os ministérios planeiam, orçamentam e acompanham o desenvolvimento do país.",
  sources: "De onde vêm os números",
  sourcesText: "Dos ministérios, do instituto nacional de estatística e de organizações internacionais, como o Banco Mundial e as Nações Unidas. Os números internacionais são muitas vezes estimativas e podem ser diferentes dos nacionais. A página de cada indicador explica o que ele mede.",
  protect: "Proteção das pessoas",
  privacy: "Privacidade",
  privacyText: "Não precisa de conta, e o sítio não tem publicidade nem estatísticas de visitantes. O seu navegador guarda a língua que escolheu. Por segurança, o servidor guarda um registo técnico de cada pedido com o endereço de rede.",
  accessibility: "Acessibilidade",
  accessibilityText: "O sítio foi feito para funcionar com teclado, leitor de ecrã e ecrã pequeno, seguindo as diretrizes WCAG 2.2, nível AA. Foi verificado com ferramentas automáticas, mas ainda não por um perito independente.",
  contact: "Contacto",
  indicatorsCsv: "Indicadores (CSV)",
  valuesCsv: "Valores (CSV)",
  projectsCsv: "Projetos (CSV)",
  json: "Para programadores (JSON)",
};

const tet: Record<Key, string> = {
  noticeTitle: "Ida-ne'e la'ós portál ofisiál ministériu nian.",
  noticeText: "Ida-ne'e projetu pesoál, harii atu komprende SPIMIS.",
  projects: "Projetu investimentu",
  projectsText: "Projetu investimentu públiku ne'ebé Governu aprova no publika ona.",
  searchProjects: "Buka projetu",
  noProjects: "Seidauk publika projetu ida. Projetu ne'ebé aprova ona sei mosu iha ne'e bainhira verifika tiha ninia deskrisaun públika.",
  noProjectsMatch: "La iha projetu ne'ebé tuir buka ne'e.",
  publishedOn: "Publika iha",
  title: "Rezultadu dezenvolvimentu Timor-Leste nian",
  subtitle: "Oinsá rai ne'e la'o iha ekonomia, saúde, edukasaun no infraestrutura, no la'o ona to'o ne'ebé ba nia meta sira. Númeru sira mai husi ministériu sira, institutu nasionál estatístika nian no organizasaun internasionál sira.",
  staffLogin: "Asesu ba funsionáriu",
  language: "Lian",
  indicators: "Indikadór",
  withData: "ho dadus",
  "status.achieved": "Atinji ona",
  "status.on_track": "Iha dalan loos",
  "status.at_risk": "Iha risku",
  "status.off_track": "Tarde ona",
  "status.no_target": "La iha meta",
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
  results: "Rezultadu",
  institution: "Ministériu Planeamentu no Investimentu Estratéjiku",
  system: "Sistema Informasaun Planeamentu Estratéjiku no Jestaun Investimentu",
  menu: "Menu",
  skip: "Ba kedas konteúdu",
  keyFigures: "Númeru prinsipál sira",
  allIndicators: "Indikadór tuir asuntu",
  withTarget: "Indikadór {n} husi {total} mak iha meta.",
  topic: "Asuntu",
  allTopics: "Asuntu hotu",
  by: "to'o",
  clear: "Hamoos filtru sira",
  readAbout: "Oinsá lee númeru sira-ne'e",
  facts: "Kona-ba indikadór ne'e",
  code: "Kódigu",
  municipality: "Munisípiu",
  allMinistries: "Ministériu hotu",
  about: "Kona-ba númeru sira",
  aboutSite: "Kona-ba sítiu ne'e",
  aboutSiteText: "Sítiu ne'e hatudu rezultadu dezenvolvimentu no projetu investimentu públiku ne'ebé ministériu deside atu publika. Sira mai husi sistema ne'ebé ministériu sira uza atu halo planu, orsamentu no akompaña dezenvolvimentu rai nian.",
  sources: "Númeru sira mai husi ne'ebé",
  sourcesText: "Husi ministériu sira, institutu nasionál estatístika nian no organizasaun internasionál sira, hanesan Banku Mundiál no Nasoens Unidas. Númeru internasionál dala barak estimativa de'it no bele la hanesan ho númeru nasionál. Pájina indikadór ida-idak nian esplika saida mak nia sukat.",
  protect: "Proteje ema",
  privacy: "Privasidade",
  privacyText: "La presiza konta, no sítiu ne'e la iha publisidade ka estatístika vizitante nian. Ita-nia navegadór rai lian ne'ebé ita hili. Ba seguransa, servidór rai rejistu tékniku ba pedidu ida-idak ho nia enderesu rede.",
  accessibility: "Asesibilidade",
  accessibilityText: "Sítiu ne'e halo atu bele uza ho tekladu, leitór ekrã no ekrã ki'ik, tuir matadalan WCAG 2.2, nivel AA. Verifika ona ho ferramenta automátika, maibé seidauk husi peritu independente.",
  contact: "Kontaktu",
  indicatorsCsv: "Indikadór (CSV)",
  valuesCsv: "Valór (CSV)",
  projectsCsv: "Projetu (CSV)",
  json: "Ba programadór (JSON)",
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
  small_group_threshold: number;
  frameworks: { code: string; label: string; count: number }[];
  sectors: { id: number; name: string; count: number }[];
  summary: { indicators: number; with_data: number; by_status: Partial<Record<Status, number>> };
  indicators: PublicIndicator[];
}

export interface PublicIndicatorDetail extends PublicIndicator {
  formula: string;
  small_group_threshold: number;
  breakdowns: { dimension: string; label: string; period: string; rows: { category: string; value: number | null }[] }[];
}

export function fmt(value: number | null | undefined, locale: Locale) {
  if (value === null || value === undefined) return "—";
  return value.toLocaleString(locale === "en" ? "en-GB" : "pt-PT", { maximumFractionDigits: 2 });
}
