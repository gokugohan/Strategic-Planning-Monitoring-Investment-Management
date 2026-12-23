import type { Locale } from "./i18n";

/*
 * Text of the data collection page and of working without a connection. pt and
 * tet must have every English key. The Tetum still needs a native speaker's review.
 */

const en = {
  "collect.title": "Data collection",
  "collect.online": "Online",
  "collect.offline": "Offline: records are kept on this device",
  "collect.indicator": "Indicator",
  "collect.add": "Add record",
  "collect.queue": "Records waiting to be sent",
  "collect.sync": "Send now",
  "collect.syncing": "Sending…",
  "collect.empty": "No records are waiting.",
  "collect.template": "Template",
  "collect.templateFailed": "The template could not be downloaded.",
  "collect.viewOnly": "Your role can view collected data but not enter values.",
  "collect.noIndicators":
    "The indicator list is not on this device yet. Open this page once with a connection.",
  "collect.sent": "Records sent: {n}.",
  "collect.refused": "Records not accepted: {n}. See the reason next to each one.",
  "collect.noConnection": "No connection. The records are still on this device.",
  "collect.signInAgain": "Your session has ended. Sign in again to send the records.",
  "collect.otherAccount":
    "Someone else has signed in on this device. Nothing was sent. Reload the page.",
  "collect.serverError": "The server could not take the records. They are still on this device.",
  "collect.saveFailed": "The record could not be saved on this device.",
  "collect.othersWaiting":
    "Records from other people on this device: {n}. Each person must sign in to send their own.",
  "collect.pending": "waiting",
  "collect.error": "not accepted",
  "collect.remove": "Remove record",
  "collect.total": "Total",
  "me.field.year": "Year",
  "me.field.quarter": "Quarter",
  "me.field.dimension": "Disaggregation",
  "me.field.category": "Category",
  "me.field.value": "Value",
  "offline.pageTitle": "This page needs a connection",
  "offline.pageText": "Without a connection you can only use data collection.",
  "offline.openCollect": "Open data collection",
  "offline.signInTitle": "No connection",
  "offline.signInText": "Connect to the internet to sign in.",
  "offline.retry": "Try again",
  "offline.unsent": "Records waiting to be sent: {n}",
};

type Text = Record<keyof typeof en, string>;

const pt: Text = {
  "collect.title": "Recolha de dados",
  "collect.online": "Com ligação",
  "collect.offline": "Sem ligação: os registos ficam neste dispositivo",
  "collect.indicator": "Indicador",
  "collect.add": "Adicionar registo",
  "collect.queue": "Registos por enviar",
  "collect.sync": "Enviar agora",
  "collect.syncing": "A enviar…",
  "collect.empty": "Não há registos por enviar.",
  "collect.template": "Modelo",
  "collect.templateFailed": "Não foi possível descarregar o modelo.",
  "collect.viewOnly": "O seu perfil permite ver os dados recolhidos, mas não introduzir valores.",
  "collect.noIndicators":
    "A lista de indicadores ainda não está neste dispositivo. Abra esta página uma vez com ligação.",
  "collect.sent": "Registos enviados: {n}.",
  "collect.refused": "Registos não aceites: {n}. Veja o motivo junto de cada um.",
  "collect.noConnection": "Sem ligação. Os registos continuam neste dispositivo.",
  "collect.signInAgain": "A sua sessão terminou. Inicie sessão novamente para enviar os registos.",
  "collect.otherAccount":
    "Outra pessoa iniciou sessão neste dispositivo. Nada foi enviado. Recarregue a página.",
  "collect.serverError":
    "O servidor não conseguiu receber os registos. Continuam neste dispositivo.",
  "collect.saveFailed": "Não foi possível guardar o registo neste dispositivo.",
  "collect.othersWaiting":
    "Registos de outras pessoas neste dispositivo: {n}. Cada pessoa tem de iniciar sessão para enviar os seus.",
  "collect.pending": "por enviar",
  "collect.error": "não aceite",
  "collect.remove": "Remover registo",
  "collect.total": "Total",
  "me.field.year": "Ano",
  "me.field.quarter": "Trimestre",
  "me.field.dimension": "Desagregação",
  "me.field.category": "Categoria",
  "me.field.value": "Valor",
  "offline.pageTitle": "Esta página precisa de ligação",
  "offline.pageText": "Sem ligação, só pode usar a recolha de dados.",
  "offline.openCollect": "Abrir a recolha de dados",
  "offline.signInTitle": "Sem ligação",
  "offline.signInText": "Ligue-se à internet para iniciar sessão.",
  "offline.retry": "Tentar novamente",
  "offline.unsent": "Registos por enviar: {n}",
};

const tet: Text = {
  "collect.title": "Rekolla dadus",
  "collect.online": "Iha ligasaun",
  "collect.offline": "Laiha ligasaun: rejistu sira rai iha aparellu ne'e",
  "collect.indicator": "Indikadór",
  "collect.add": "Aumenta rejistu",
  "collect.queue": "Rejistu sira ne'ebé seidauk haruka",
  "collect.sync": "Haruka agora",
  "collect.syncing": "Haruka hela…",
  "collect.empty": "Laiha rejistu ne'ebé hein atu haruka.",
  "collect.template": "Modelu",
  "collect.templateFailed": "La konsege hatún modelu.",
  "collect.viewOnly": "Ita-nia papél bele haree dadus, maibé labele hatama valór.",
  "collect.noIndicators":
    "Lista indikadór seidauk iha aparellu ne'e. Loke pájina ne'e dala ida ho ligasaun.",
  "collect.sent": "Rejistu ne'ebé haruka ona: {n}.",
  "collect.refused": "Rejistu ne'ebé la simu: {n}. Haree razaun iha rejistu ida-idak.",
  "collect.noConnection": "Laiha ligasaun. Rejistu sira sei iha aparellu ne'e.",
  "collect.signInAgain": "Ita-nia sesaun hotu ona. Tama fali atu haruka rejistu sira.",
  "collect.otherAccount":
    "Ema seluk tama ona iha aparellu ne'e. Seidauk haruka buat ida. Loke fali pájina ne'e.",
  "collect.serverError": "Servidór la konsege simu rejistu sira. Sira sei iha aparellu ne'e.",
  "collect.saveFailed": "La konsege rai rejistu iha aparellu ne'e.",
  "collect.othersWaiting":
    "Rejistu ema seluk nian iha aparellu ne'e: {n}. Ema ida-idak tenke tama atu haruka ninian rasik.",
  "collect.pending": "hein hela",
  "collect.error": "la simu",
  "collect.remove": "Hasai rejistu",
  "collect.total": "Totál",
  "me.field.year": "Tinan",
  "me.field.quarter": "Trimestre",
  "me.field.dimension": "Dezagregasaun",
  "me.field.category": "Kategoria",
  "me.field.value": "Valór",
  "offline.pageTitle": "Pájina ne'e presiza ligasaun",
  "offline.pageText": "Bainhira laiha ligasaun, bele uza de'it rekolla dadus.",
  "offline.openCollect": "Loke rekolla dadus",
  "offline.signInTitle": "Laiha ligasaun",
  "offline.signInText": "Liga ba internet atu tama.",
  "offline.retry": "Koko fali",
  "offline.unsent": "Rejistu ne'ebé seidauk haruka: {n}",
};

export const COLLECT_TEXT: Record<Locale, Text> = { en, pt, tet };
