"""Words of the exported reports, in the language of the person's account.

English text -> (Portuguese, Tetum). ``say`` returns the English text for
anything not listed, such as names entered by users. test_words.py checks that
every fixed text of the reports is here. The Tetum still needs review by a
native speaker.
"""

from contextvars import ContextVar

from apps.notifications.texts import supported

_language: ContextVar[str] = ContextVar("report_language", default="en")

WORDS = {
    # Reports
    "Indicator Progress": ("Progresso dos indicadores", "Progresu indikadór sira"),
    "Baseline, target and latest value with progress toward the target.": (
        "Valor de base, meta e último valor, com o progresso para a meta.",
        "Valór baze, meta no valór ikus, ho progresu ba meta.",
    ),
    "Indicator Values": ("Valores dos indicadores", "Valór indikadór sira"),
    "Every approved value, including breakdowns, one row each.": (
        "Todos os valores aprovados, incluindo desagregações, um por linha.",
        "Valór hotu ne'ebé aprova ona, ho dezagregasaun, ida ba liña ida.",
    ),
    "Strategic Goals": ("Objetivos estratégicos", "Objetivu estratéjiku sira"),
    "Goals of each framework with their status and indicator achievement.": (
        "Objetivos de cada quadro, com o estado e a realização dos indicadores.",
        "Objetivu kuadru ida-idak nian, ho estadu no realizasaun indikadór sira.",
    ),
    "Project Proposals": ("Propostas de projeto", "Proposta projetu sira"),
    "Project proposals with current approval status.": (
        "Propostas de projeto com o estado atual da aprovação.",
        "Proposta projetu sira ho estadu aprovasaun atuál.",
    ),
    "Budget Execution": ("Execução orçamental", "Ezekusaun orsamentu"),
    "Allocated, committed, spent and execution rate by ministry and fiscal year.": (
        "Alocado, comprometido, gasto e taxa de execução por ministério e ano fiscal.",
        "Aloka, kompromete, gasta no taxa ezekusaun tuir ministériu no tinan fiskál.",
    ),
    "Indicator sheets": ("Fichas de indicadores", "Fixa indikadór sira"),
    "Programme report": ("Relatório do programa", "Relatóriu programa"),
    # Column headings and labels
    "Code": ("Código", "Kódigu"),
    "Indicator": ("Indicador", "Indikadór"),
    "Indicator code": ("Código do indicador", "Kódigu indikadór"),
    "Ministry": ("Ministério", "Ministériu"),
    "Unit": ("Unidade", "Unidade"),
    "Baseline": ("Valor de base", "Valór baze"),
    "Baseline year": ("Ano de base", "Tinan baze"),
    "Target": ("Meta", "Meta"),
    "Target year": ("Ano da meta", "Tinan meta nian"),
    "Latest": ("Último valor", "Valór ikus"),
    "Latest period": ("Último período", "Períodu ikus"),
    "Progress %": ("Progresso %", "Progresu %"),
    "Year": ("Ano", "Tinan"),
    "Quarter": ("Trimestre", "Trimestre"),
    "Dimension": ("Dimensão", "Dimensaun"),
    "Category": ("Categoria", "Kategoria"),
    "Category label": ("Nome da categoria", "Naran kategoria"),
    "Value": ("Valor", "Valór"),
    "Framework": ("Quadro", "Kuadru"),
    "Goal": ("Objetivo", "Objetivu"),
    "Status": ("Estado", "Estadu"),
    "Indicators": ("Indicadores", "Indikadór sira"),
    "With data": ("Com dados", "Iha dadus"),
    "Avg. achievement %": ("Realização média %", "Média realizasaun %"),
    "Title": ("Título", "Títulu"),
    "Estimated Cost": ("Custo estimado", "Kustu estimadu"),
    "Priority": ("Prioridade", "Prioridade"),
    "Fiscal Year": ("Ano fiscal", "Tinan fiskál"),
    "Fiscal year": ("Ano fiscal", "Tinan fiskál"),
    "Allocated": ("Alocado", "Aloka ona"),
    "Committed": ("Comprometido", "Kompromete ona"),
    "Available": ("Disponível", "Disponivel"),
    "Spent": ("Gasto", "Gasta ona"),
    "Execution": ("Execução", "Ezekusaun"),
    "Execution %": ("Execução %", "Ezekusaun %"),
    "Budget": ("Orçamento", "Orsamentu"),
    "Budget line": ("Linha orçamental", "Liña orsamentu"),
    "Funding source": ("Fonte de financiamento", "Fonte finansiamentu"),
    "Current": ("Atual", "Atuál"),
    "Achievement": ("Realização", "Realizasaun"),
    "Period": ("Período", "Períodu"),
    "Entered": ("Introduzido", "Hatama"),
    "Final target": ("Meta final", "Meta finál"),
    "Yearly targets": ("Metas anuais", "Meta tinan-tinan"),
    "Source": ("Fonte", "Fonte"),
    "Group": ("Grupo", "Grupu"),
    "Responsible ministry": ("Ministério responsável", "Ministériu responsavel"),
    "Sector": ("Setor", "Setór"),
    "Programme": ("Programa", "Programa"),
    "Unit · frequency": ("Unidade · frequência", "Unidade · frekuénsia"),
    "Direction": ("Sentido", "Diresaun"),
    "Formula": ("Fórmula", "Fórmula"),
    "Definition version": ("Versão da definição", "Versaun definisaun"),
    "Outcome": ("Resultado", "Rezultadu"),
    "Objective": ("Objetivo específico", "Objetivu espesífiku"),
    "Budget ceiling": ("Teto orçamental", "Limite orsamentu"),
    # Headings and sentences
    "Trend": ("Tendência", "Tendénsia"),
    "Values over time": ("Valores ao longo do tempo", "Valór tuir tempu"),
    "Latest breakdowns": ("Últimas desagregações", "Dezagregasaun ikus"),
    "Budget and execution": ("Orçamento e execução", "Orsamentu no ezekusaun"),
    "Budget lines {year}": ("Linhas orçamentais {year}", "Liña orsamentu {year}"),
    "Indicators (data up to {period})": (
        "Indicadores (dados até {period})",
        "Indikadór sira (dadus to'o {period})",
    ),
    "No data": ("Sem dados", "Laiha dadus"),
    "No data matches these filters.": (
        "Nenhum dado corresponde a estes filtros.",
        "Laiha dadus ne'ebé tuir filtru sira-ne'e.",
    ),
    "No indicators match these filters.": (
        "Nenhum indicador corresponde a estes filtros.",
        "Laiha indikadór ne'ebé tuir filtru sira-ne'e.",
    ),
    "No values recorded for this period.": (
        "Sem valores registados para este período.",
        "Laiha valór ne'ebé rejista ba períodu ne'e.",
    ),
    "No indicators are linked to this programme.": (
        "Nenhum indicador está ligado a este programa.",
        "Laiha indikadór ne'ebé liga ba programa ne'e.",
    ),
    "data up to {period}": ("dados até {period}", "dadus to'o {period}"),
    "year {year}": ("ano {year}", "tinan {year}"),
    "funding source": ("fonte de financiamento", "fonte finansiamentu"),
    "Every allocation with its funding source, commitments and spending.": (
        "Todas as dotações com a fonte de financiamento, os compromissos e os gastos.",
        "Alokasaun hotu ho fonte finansiamentu, kompromisu no gastu.",
    ),
    "Budget lines": ("Linhas orçamentais", "Liña orsamentu sira"),
    "Projects": ("Projetos", "Projetu sira"),
    "Project": ("Projeto", "Projetu"),
    "Approved projects with their stage, progress, dates and money. A year keeps the projects active in it.": (
        "Projetos aprovados com a fase, o progresso, as datas e o dinheiro. Um ano mantém os projetos ativos nesse ano.",
        "Projetu aprovadu sira ho faze, progresu, data no osan. Tinan ida hatudu projetu ne'ebé la'o iha tinan ne'e.",
    ),
    "Current status": ("Estado atual", "Estadu atuál"),
    "Year submitted (drafts: created)": (
        "Ano de submissão (rascunhos: criação)",
        "Tinan submete (rascuñu: kria)",
    ),
    "Municipality": ("Município", "Munisípiu"),
    "Current stage": ("Fase atual", "Faze atuál"),
    "Physical progress %": ("Progresso físico %", "Progresu fíziku %"),
    "Start": ("Início", "Hahú"),
    "End": ("Fim", "Remata"),
    "Planning": ("Planeamento", "Planeamentu"),
    "Design": ("Conceção", "Dezeñu"),
    "Procurement": ("Contratação", "Aprovizionamentu"),
    "Construction": ("Construção", "Konstrusaun"),
    "Implementation": ("Implementação", "Implementasaun"),
    "Maintenance": ("Manutenção", "Manutensaun"),
    "Donor report": ("Relatório para doadores", "Relatóriu ba doadór"),
    "What one funding source paid for in a fiscal year, in the sections you choose.": (
        "O que uma fonte de financiamento pagou num ano fiscal, nas secções que escolher.",
        "Buat ne'ebé fonte finansiamentu ida selu iha tinan fiskál ida, iha seksaun ne'ebé ita hili.",
    ),
    "Results of funded programmes": (
        "Resultados dos programas financiados",
        "Rezultadu programa ne'ebé finansia",
    ),
    "Allocated by this source": ("Alocado por esta fonte", "Aloka husi fonte ne'e"),
    "Total": ("Total", "Totál"),
    "all data": ("todos os dados", "dadus hotu"),
    "ministry": ("ministério", "ministériu"),
    "sector": ("setor", "setór"),
    "program": ("programa", "programa"),
    "framework": ("quadro", "kuadru"),
    "all ministries": ("todos os ministérios", "ministériu hotu"),
    "funded by {sources}": ("financiado por {sources}", "finansia hosi {sources}"),
    "no ministry": ("sem ministério", "laiha ministériu"),
    "Generated {when} by {who} · Data for {scope}": (
        "Gerado em {when} por {who} · Dados de {scope}",
        "Halo iha {when} hosi {who} · Dadus hosi {scope}",
    ),
    "Page {n}": ("Página {n}", "Pájina {n}"),
    # Coded values
    "Strategic Development Plan 2011–2030": (
        "Plano Estratégico de Desenvolvimento 2011–2030",
        "Planu Estratéjiku Dezenvolvimentu 2011–2030",
    ),
    "Medium-Term Plan 2026–2030": (
        "Plano de Médio Prazo 2026–2030",
        "Planu Médiu Prazu 2026–2030",
    ),
    "Sustainable Development Goals": (
        "Objetivos de Desenvolvimento Sustentável",
        "Objetivu Dezenvolvimentu Sustentável",
    ),
    "ASEAN Commitments": ("Compromissos da ASEAN", "Kompromisu ASEAN"),
    "Draft": ("Rascunho", "Rascuñu"),
    "On Track": ("No bom caminho", "La'o tuir planu"),
    "At Risk": ("Em risco", "Iha risku"),
    "Delayed": ("Atrasado", "Atrazadu"),
    "Completed": ("Concluído", "Kompletu"),
    "Cancelled": ("Cancelado", "Kansela"),
    "Submitted": ("Submetida", "Submete ona"),
    "Technical Review": ("Análise técnica", "Análize téknika"),
    "Financial Review": ("Análise financeira", "Análize finanseira"),
    "Final Approval": ("Aprovação final", "Aprovasaun finál"),
    "Revision Requested": ("Correções pedidas", "Husu ona korresaun"),
    "Approved": ("Aprovada", "Aprova ona"),
    "Rejected": ("Rejeitada", "Rejeita ona"),
    "Annual": ("Anual", "Tinan-tinan"),
    "Semi-annual": ("Semestral", "Semestrál"),
    "Quarterly": ("Trimestral", "Trimestrál"),
    "Monthly": ("Mensal", "Fulan-fulan"),
    "Higher is better": ("Quanto maior, melhor", "Boot liu di'ak liu"),
    "Lower is better": ("Quanto menor, melhor", "Ki'ik liu di'ak liu"),
    "Neutral / track only": ("Neutro / só acompanhar", "Neutru / akompaña de'it"),
    "Online entry": ("Introdução em linha", "Hatama online"),
    "Offline sync": ("Recolha sem ligação", "Rekolla la ho internet"),
    "Bulk import": ("Importação", "Importasaun"),
    "total": ("total", "totál"),
    "sex": ("sexo", "seksu"),
    "disability": ("deficiência", "defisiénsia"),
    "municipality": ("município", "munisípiu"),
    "age": ("idade", "idade"),
    "institution": ("instituição", "instituisaun"),
    "Male": ("Masculino", "Mane"),
    "Female": ("Feminino", "Feto"),
    "With disability": ("Com deficiência", "Ho defisiénsia"),
    "Without disability": ("Sem deficiência", "La ho defisiénsia"),
    # References
    "References": ("Referências", "Referénsia sira"),
    "The official figures in this report were taken from these documents. "
    "Other figures were entered by the users of the system.": (
        "Os números oficiais deste relatório foram retirados destes documentos. "
        "Os outros números foram introduzidos pelos utilizadores do sistema.",
        "Númeru ofisiál iha relatóriu ne'e mai husi dokumentu sira-ne'e. "
        "Númeru seluk uzuáriu sistema nian mak hatama.",
    ),
    "No.": ("N.º", "Nú."),
    "Document": ("Documento", "Dokumentu"),
    "Place": ("Local", "Fatin"),
    "Kind of figures": ("Tipo de números", "Tipu númeru"),
    "Published": ("Publicado", "Publika"),
    "Address": ("Endereço", "Enderesu"),
    "Final": ("Definitivo", "Finál"),
    "Preliminary": ("Preliminar", "Preliminár"),
    "Part of the year": ("Parte do ano", "Parte tinan nian"),
    "Projection": ("Projeção", "Projesaun"),
    "International estimate": ("Estimativa internacional", "Estimativa internasionál"),
    "page {n}": ("página {n}", "pájina {n}"),
    "pages {n}": ("páginas {n}", "pájina {n}"),
    # Comparison of two years
    "Item": ("Elemento", "Elementu"),
    "Difference": ("Diferença", "Diferensa"),
    "Change %": ("Variação %", "Mudansa %"),
    "Result": ("Resultado", "Rezultadu"),
    "Value {year}": ("Valor {year}", "Valór {year}"),
    "Period of the value {year}": ("Período do valor {year}", "Valór nia períodu {year}"),
    "Target {year}": ("Meta {year}", "Meta {year}"),
    "Achievement % {year}": ("Realização % {year}", "Realizasaun % {year}"),
    "Better": ("Melhor", "Di'ak liu"),
    "Worse": ("Pior", "Aat liu"),
    "No change": ("Sem alteração", "La iha mudansa"),
    "Changed": ("Alterado", "Muda"),
    "No data to compare": ("Sem dados para comparar", "La iha dadus atu kompara"),
    "No newer value": ("Sem valor mais recente", "La iha valór foun liu"),
    "Year against quarter: not judged": (
        "Ano face a trimestre: sem avaliação", "Tinan kompara ho trimestre: la avalia",
    ),
    "Comparison of {a} and {b}": ("Comparação de {a} e {b}", "Komparasaun {a} ho {b}"),
}


def speak(language: str) -> None:
    """Write the reports made after this in ``language``. Called at the start
    of every request or task that makes one."""
    _language.set(supported(language))


def say(text, **values):
    language = _language.get()
    if language != "en" and text in WORDS:
        text = WORDS[text][0 if language == "pt" else 1]
    return text.format(**values) if values else text
