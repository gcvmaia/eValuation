# sec.py
# Busca dados de empresas americanas na API pública da SEC (sem chave) e tira deles
# os quatro números que o formulário usa. Também acha a empresa pelo ticker ou pelo nome.

import os
import re
from datetime import date

import requests

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
ANNUAL_FORMS = ("10-K", "10-K/A")

# Empresas usam nomes (tags) diferentes para a mesma conta: tentamos na ordem.
TAGS = {
    "ocf": ["NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
              "PaymentsForCapitalImprovements", "PaymentsToAcquireOtherPropertyPlantAndEquipment"],
    # Dívida de longo prazo SEM a parte que vence em 12 meses
    "debt_noncurrent": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"],
    # Dívida de longo prazo total (com a parte de curto prazo), usada se faltar a de cima
    "debt_long_total": ["LongTermDebt"],
    # Toda a dívida de curto prazo de uma vez (empréstimos + parcela da dívida longa)
    "debt_current_total": ["DebtCurrent"],
    # Parcela da dívida longa que vence em 12 meses
    "debt_current_ltd": ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"],
    # Empréstimos de curto prazo: total num tag só, ou em partes (a Coca-Cola usa
    # CommercialPaper + OtherShortTermBorrowings)
    "debt_short": ["ShortTermBorrowings"],
    "debt_cp": ["CommercialPaper"],
    "debt_other_short": ["OtherShortTermBorrowings"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue",
             "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "Cash"],
    "eps": ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted"],
    "shares_gaap": ["CommonStockSharesOutstanding"],
    # Último recurso: média de ações diluídas do ano (não é o número em circulação)
    "shares_diluted": ["WeightedAverageNumberOfDilutedSharesOutstanding"],
    "assets": ["Assets"],
    "liabilities": ["Liabilities"],
    "equity": ["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "StockholdersEquity"],
    "liab_equity": ["LiabilitiesAndStockholdersEquity"],
}


class SecError(Exception):
    """Erro ao falar com a SEC (rede, empresa inexistente etc.)."""


def user_agent():
    """A SEC pede um User-Agent descritivo. O contato vem da variável SEC_CONTACT (.env)."""
    contact = os.environ.get("SEC_CONTACT", "").strip()
    base = "eValuation/1.0 (CS50x student project"
    return f"{base}; {contact})" if contact else base + ")"


def get_json(url):
    """Baixa um JSON da SEC. Qualquer falha vira SecError com uma mensagem curta."""
    try:
        response = requests.get(url, headers={"User-Agent": user_agent()}, timeout=20)
    except requests.RequestException as error:
        raise SecError(type(error).__name__) from error
    if response.status_code == 404:
        raise SecError("404")
    if response.status_code != 200:
        raise SecError(f"HTTP {response.status_code}")
    return response.json()


# ---------------------------------------------------------------- busca por nome

def download_ticker_list():
    """Lista pública da SEC: ticker, nome e CIK de cada empresa."""
    data = get_json(TICKERS_URL)
    return [{"cik": int(row["cik_str"]), "ticker": row["ticker"].upper(), "name": row["title"]}
            for row in data.values()]


def normalize(text):
    """Nome simplificado para comparar: minúsculas, sem pontuação e sem Inc, Corp etc."""
    words = re.sub(r"[^a-z0-9 ]", " ", text.lower()).split()
    ignore = {"inc", "corp", "corporation", "co", "company", "ltd", "plc", "the", "holdings", "group"}
    return " ".join(w for w in words if w not in ignore)


def search_companies(query, companies, limit=8):
    """Acha empresas pelo ticker ou pelo nome. Devolve as melhores, uma por CIK."""
    q_ticker = query.strip().upper()
    q_name = normalize(query)
    if not q_ticker:
        return []
    scored = []
    for company in companies:
        name = normalize(company["name"])
        if company["ticker"] == q_ticker:
            score = 100
        elif q_name and name == q_name:
            score = 90
        elif q_name and name.startswith(q_name):
            score = 70
        elif q_name and all(word in name.split() for word in q_name.split()):
            score = 50
        elif q_name and len(q_name) >= 3 and re.search(r"\b" + re.escape(q_name), name):
            score = 40
        else:
            continue
        scored.append((score, len(company["name"]), company))
    scored.sort(key=lambda item: (-item[0], item[1]))
    results, seen = [], set()
    for score, _, company in scored:
        if company["cik"] not in seen:
            seen.add(company["cik"])
            results.append(company)
        if len(results) == limit:
            break
    return results


# ---------------------------------------------------------------- leitura dos fatos

def is_annual(entry):
    """Fluxo de um ano inteiro (entre 350 e 380 dias)."""
    if "start" not in entry:
        return False
    days = (date.fromisoformat(entry["end"]) - date.fromisoformat(entry["start"])).days
    return 350 <= days <= 380


def choose_entry(entries):
    """Várias entradas do mesmo número para o mesmo período: usa a de entrega mais
    recente; se empatar, a última que aparece. Diz também se os valores divergiam."""
    best = None
    for entry in entries:
        if best is None or entry["filed"] >= best["filed"]:
            best = entry
    diverged = len({e["val"] for e in entries}) > 1
    return best, diverged


def pick(facts, group, period_end, unit="USD", flow=False, namespace="us-gaap"):
    """Procura o primeiro tag do grupo que tenha valor no 10-K para a data pedida.
    Devolve (valor, tag, entrada, divergiu) ou (None, None, None, False)."""
    for tag in TAGS[group]:
        node = facts.get(namespace, {}).get(tag)
        if not node:
            continue
        entries = [e for e in node.get("units", {}).get(unit, [])
                   if e.get("form") in ANNUAL_FORMS and e.get("end") == period_end
                   and (is_annual(e) if flow else "start" not in e)]
        if entries:
            best, diverged = choose_entry(entries)
            return best["val"], tag, best, diverged
    return None, None, None, False


def latest_period(facts):
    """Data de fim do ano fiscal mais recente com fluxo de caixa num 10-K."""
    best = None
    for tag in TAGS["ocf"]:
        node = facts.get("us-gaap", {}).get(tag)
        if not node:
            continue
        for entry in node.get("units", {}).get("USD", []):
            if entry.get("form") in ANNUAL_FORMS and is_annual(entry):
                if best is None or (entry["end"], entry["filed"]) > (best["end"], best["filed"]):
                    best = entry
    return best


def cover_shares(facts, accession):
    """Ações em circulação da capa do relatório (dei), do mesmo 10-K.
    Empresas com várias classes de ação informam uma linha por classe: somamos."""
    node = facts.get("dei", {}).get("EntityCommonStockSharesOutstanding")
    if not node:
        return None
    entries = [e for e in node.get("units", {}).get("shares", []) if e.get("accn") == accession]
    if not entries:
        return None
    last_date = max(e["end"] for e in entries)
    return sum(e["val"] for e in entries if e["end"] == last_date)


def extract(raw):
    """Transforma o JSON companyfacts nos dados do formulário, com verificações.
    Valores em USD (unidades) e ações em unidades; a tela converte para a escala."""
    facts = raw.get("facts", {})
    anchor = latest_period(facts)
    if anchor is None:
        return {"name": raw.get("entityName"), "no_data": True}

    end = anchor["end"]
    tags, warnings, missing, diverged_fields = {}, [], [], []

    def get(group, **options):
        value, tag, entry, diverged = pick(facts, group, end, **options)
        if tag:
            tags[group] = tag
        if diverged:
            diverged_fields.append((group, entry["filed"]))
        return value

    # Fluxo de caixa livre = caixa das operações − capex (recalculado das duas contas)
    ocf = get("ocf", flow=True)
    capex = get("capex", flow=True)
    fcf = ocf - capex if ocf is not None and capex is not None else None
    if fcf is None:
        missing.append("fcf")

    # Dívida total = longo prazo + curto prazo (empréstimos e parcela que vence no ano)
    noncurrent = get("debt_noncurrent")
    long_total = get("debt_long_total") if noncurrent is None else None
    current_total = get("debt_current_total")
    current_ltd = short = None
    if current_total is None:
        short = get("debt_short")
        if short is None:
            commercial_paper = get("debt_cp")
            pieces = [v for v in (commercial_paper, get("debt_other_short")) if v is not None]
            short = sum(pieces) if pieces else None
            if commercial_paper:
                # Algumas empresas (ex.: McDonald's) já contam o commercial paper dentro da
                # dívida de longo prazo; o XBRL não diz isso, então avisamos.
                warnings.append({"key": "wCommercialPaper", "value": commercial_paper})
        if long_total is None:  # LongTermDebt já inclui a parcela de curto prazo
            current_ltd = get("debt_current_ltd")
    debt_parts = [v for v in (noncurrent, long_total, current_total, current_ltd, short) if v is not None]
    total_debt = sum(debt_parts) if debt_parts else None
    cash = get("cash")
    if tags.get("cash") == "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents":
        warnings.append({"key": "wRestrictedCash"})
    net_debt = total_debt - cash if total_debt is not None and cash is not None else None
    if net_debt is None:
        missing.append("debt")

    # Ações: capa do 10-K; se não houver, balanço
    shares = cover_shares(facts, anchor["accn"])
    if shares is not None:
        tags["shares"] = "dei:EntityCommonStockSharesOutstanding"
    else:
        shares = get("shares_gaap", unit="shares")
    if shares is None:
        shares = get("shares_diluted", unit="shares", flow=True)
        if shares is not None:
            warnings.append({"key": "wSharesDiluted"})
    if shares is None:
        missing.append("shares")
    elif not 1e5 <= shares <= 5e11:
        warnings.append({"key": "wShares"})

    eps = get("eps", unit="USD/shares", flow=True)
    if eps is None:
        missing.append("eps")

    # Ativo = passivo + patrimônio, com tolerância de 1%
    assets = get("assets")
    liabilities = get("liabilities")
    equity = get("equity")
    if assets and liabilities is not None and equity is not None:
        gap = abs(assets - (liabilities + equity)) / assets
    else:
        liab_equity = get("liab_equity")
        gap = abs(assets - liab_equity) / assets if assets and liab_equity is not None else None
    if gap is None:
        warnings.append({"key": "wBalanceNA"})
    elif gap > 0.01:
        warnings.append({"key": "wBalance", "pct": gap * 100})

    for group, filed in diverged_fields:
        warnings.append({"key": "wDiverge", "tag": tags.get(group, group), "filed": filed})
    if missing:
        warnings.append({"key": "wMissing", "fields": missing})

    return {
        "name": raw.get("entityName"),
        "no_data": False,
        "fiscal_year": anchor.get("fy"),
        "period_end": end,
        "filed": anchor.get("filed"),
        "form": anchor.get("form"),
        "accession": anchor.get("accn"),
        "values": {"fcf": fcf, "debt": net_debt, "shares": shares, "eps": eps},
        "parts": {"ocf": ocf, "capex": capex, "total_debt": total_debt, "cash": cash},
        "tags": tags,
        "missing": missing,
        "warnings": warnings,
    }


def is_financial(sic):
    """Bancos, corretoras e seguradoras (SIC 6000 a 6499): para eles, "dívida menos
    caixa" e fluxo de caixa livre não têm o mesmo significado que no DCF comum."""
    try:
        return 6000 <= int(sic) <= 6499
    except (TypeError, ValueError):
        return False


def fetch_company(cik):
    """Baixa e lê os dados de uma empresa pelo CIK, e confere o setor (SIC)."""
    data = extract(get_json(FACTS_URL.format(cik=int(cik))))
    try:
        profile = get_json(SUBMISSIONS_URL.format(cik=int(cik)))
        data["sic"] = profile.get("sic")
        data["sic_description"] = profile.get("sicDescription")
    except SecError:
        data["sic"] = None  # sem o setor, só não dá para avisar sobre bancos
    if not data.get("no_data") and is_financial(data["sic"]):
        data["warnings"].insert(0, {"key": "wFinancial"})
    return data
