# formatting.py
# Lê e escreve números no formato de cada idioma: 1.971,43 em português e
# 1,971.43 em inglês. Fica separado para as telas e o servidor usarem as mesmas regras.

import re


def parse_number(text, lang="pt"):
    """Converte o texto digitado em float. Vazio vira None; texto inválido levanta ValueError."""
    s = re.sub(r"[\s%$]", "", str(text or "")).removeprefix("US")
    if s == "":
        return None
    if lang == "pt":
        # "2.5" sem vírgula (e sem 3 dígitos depois do ponto) é lido como decimal
        if "," not in s and re.fullmatch(r"-?\d+\.(\d{1,2}|\d{4,})", s):
            return float(s)
        s = s.replace(".", "").replace(",", ".")
    else:
        # "10,5" no modo inglês provavelmente é vírgula decimal: recusa em vez de ler 105
        if re.search(r",\d{0,2}$|,\d{4,}", s):
            raise ValueError("decimal comma")
        s = s.replace(",", "")
    if not re.fullmatch(r"-?(\d+\.?\d*|\.\d+)", s):
        raise ValueError("invalid number")
    return float(s)


def format_number(value, lang="pt", decimals=2):
    """Número com separador de milhar e casas decimais fixas, no padrão do idioma."""
    if value is None:
        return "—"
    text = f"{value:,.{decimals}f}"  # padrão inglês: 1,971.43
    if lang == "pt":
        text = text.replace(",", "_").replace(".", ",").replace("_", ".")
    return text.replace("-", "−")


def format_input(value, lang="pt"):
    """Número para dentro de um campo: sem zeros sobrando, até 12 casas."""
    if value is None:
        return ""
    text = f"{float(f'{value:.12g}'):,.12f}".rstrip("0").rstrip(".")
    if lang == "pt":
        text = text.replace(",", "_").replace(".", ",").replace("_", ".")
    return text


def format_usd(value, lang="pt"):
    """Valor por ação em dólar: US$ 177,14 ou $177.14."""
    if value is None:
        return "—"
    sign = "−" if value < 0 else ""
    number = format_number(abs(value), lang)
    return f"{sign}US$ {number}" if lang == "pt" else f"{sign}${number}"


def format_pct(value, lang="pt"):
    """Porcentagem com 1 ou 2 casas (10,25% não vira 10,3%)."""
    decimals = 1 if round(value, 1) == round(value, 2) else 2
    return format_number(value, lang, decimals) + "%"


def format_diff(diff, lang="pt"):
    """Diferença contra o mercado com sinal: +18,1% ou −33,3%."""
    pct = round(diff * 100, 1) or 0.0  # "or" tira o −0,0
    sign = "+" if pct > 0 else ""
    return sign + format_number(pct, lang, 1) + "%"
