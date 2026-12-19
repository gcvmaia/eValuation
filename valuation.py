# valuation.py
# As fórmulas do DCF e dos múltiplos. É a "fonte da verdade": o JavaScript da tela
# faz a mesma conta só para mostrar o resultado ao vivo; ao salvar, vale esta aqui.

# Campos do formulário: (nome, obrigatório). As porcentagens chegam como o usuário
# digita (10 = 10%) e são divididas por 100 só dentro das contas.
FIELDS = [
    ("fcf", True), ("g", True), ("r", True), ("gt", True), ("debt", True), ("shares", True),
    ("eps", True), ("mult", True), ("price", False), ("var_dcf", True), ("var_mult", True),
]
DCF_FIELDS = ["fcf", "g", "r", "gt", "debt", "shares"]
SCALES = [1, 1_000, 1_000_000, 1_000_000_000]

# Tolerância para comparar porcentagens (evita 3,9000000000000004 > 3,9)
EPSILON = 1e-9

# Exemplo de referência: empresa FICTÍCIA, escala de milhões
EXAMPLE = {"fcf": 100, "g": 10, "r": 10, "gt": 3, "debt": 200, "shares": 10,
           "eps": 5, "mult": 20, "price": 150, "var_dcf": 2, "var_mult": 15}


def dcf_value(fcf, g, r, gt, debt, shares):
    """DCF de 5 anos mais valor terminal. g, r e gt em decimal (0.10 = 10%)."""
    rows = []
    sum_pv = 0
    for year in range(1, 6):
        cash = fcf * (1 + g) ** year
        pv = cash / (1 + r) ** year
        rows.append({"year": year, "cash": cash, "pv": pv})
        sum_pv += pv
    terminal = rows[-1]["cash"] * (1 + gt) / (r - gt)
    pv_terminal = terminal / (1 + r) ** 5
    enterprise = sum_pv + pv_terminal
    equity = enterprise - debt
    return {"rows": rows, "sum_pv": sum_pv, "terminal": terminal, "pv_terminal": pv_terminal,
            "enterprise": enterprise, "debt": debt, "equity": equity, "per_share": equity / shares}


def dcf_model(n):
    """Números que o navegador precisa para refazer o DCF (crescimento implícito exato)."""
    return {"fcf": n["fcf"], "r": n["r"], "gt": n["gt"], "debt": n["debt"], "shares": n["shares"]}


def complete_saved(res, n):
    """Análises salvas antes da versão 2.6 não guardavam a conta de cada cenário nem o
    modelo do DCF. Refaz só essas partes a partir dos números salvos da época; os valores
    já salvos não mudam (a conta é a mesma)."""
    if not n or any(n.get(k) is None for k in ("fcf", "r", "gt", "debt", "shares")):
        return res
    for s in res["scenarios"]:
        if not s.get("detail"):
            s["detail"] = dcf_value(n["fcf"], s["g"] / 100, n["r"] / 100, n["gt"] / 100,
                                    n["debt"], n["shares"])
    res.setdefault("model", dcf_model(n))
    return res


def market_diff(value, price):
    """Diferença contra o mercado: (valor calculado − preço) / preço."""
    if value is None or not price:
        return None
    return (value - price) / price


def validate(n, t):
    """Confere os números. n: dicionário com float ou None. t: função de tradução.
    Devolve {campo: mensagem} com os erros."""
    errors = {}
    for name, required in FIELDS:
        if required and n.get(name) is None and name not in errors:
            errors[name] = t("required")
    if n.get("r") is not None and n.get("gt") is not None and n["r"] - n["gt"] <= EPSILON:
        errors["gt"] = t("eRgt")
    if n.get("shares") is not None and n["shares"] <= 0:
        errors["shares"] = t("eShares")
    if n.get("var_dcf") is not None and n["var_dcf"] < 0:
        errors["var_dcf"] = t("eVarNeg")
    if n.get("var_mult") is not None and not 0 <= n["var_mult"] < 100:
        errors["var_mult"] = t("eVarMult")
    if n.get("price") is not None and n["price"] <= 0:
        errors["price"] = t("eInvalid")
    return errors


def compute_all(n):
    """Calcula tudo a partir de números já validados (sem erros).
    Devolve DCF, múltiplos, os três cenários e a grade de sensibilidade."""
    g, r, gt = n["g"] / 100, n["r"] / 100, n["gt"] / 100
    base = dcf_value(n["fcf"], g, r, gt, n["debt"], n["shares"])

    scenarios = []
    for key, direction in (("pess", -1), ("base", 0), ("opt", 1)):
        growth = n["g"] + direction * n["var_dcf"]
        multiple = n["mult"] * (1 + direction * n["var_mult"] / 100)
        detail = dcf_value(n["fcf"], growth / 100, r, gt, n["debt"], n["shares"])
        dcf = detail["per_share"]
        mult = n["eps"] * multiple
        scenarios.append({"key": key, "g": growth, "multiple": multiple, "dcf": dcf, "mult": mult,
                          "dcf_diff": market_diff(dcf, n["price"]),
                          "mult_diff": market_diff(mult, n["price"]),
                          "detail": detail})  # conta completa, para a tabela ano a ano

    # Sensibilidade: linhas r−2..r+2 pontos, colunas gt−1..gt+1 (passo 0,5)
    rates = [n["r"] + d for d in (-2, -1, 0, 1, 2)]
    growths = [n["gt"] + d for d in (-1, -0.5, 0, 0.5, 1)]
    grid = []
    for rate in rates:
        line = []
        for growth in growths:
            if rate - growth <= EPSILON:
                line.append(None)  # aparece como "—"
            else:
                line.append(dcf_value(n["fcf"], g, rate / 100, growth / 100, n["debt"], n["shares"])["per_share"])
        grid.append(line)

    return {"dcf": base, "mult": {"per_share": n["eps"] * n["mult"]}, "scenarios": scenarios,
            "model": dcf_model(n),
            "sens": {"rates": rates, "growths": growths, "grid": grid}, "price": n["price"],
            "var_dcf": n["var_dcf"], "var_mult": n["var_mult"]}
