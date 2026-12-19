# app.py
# O servidor Flask: recebe os formulários, calcula com valuation.py, guarda o
# histórico e o cache no SQLite (cs50.SQL) e busca dados na SEC pelo sec.py.

import json
import os
from datetime import datetime, timedelta

from cs50 import SQL
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, session, url_for

import sec
from formatting import format_diff, format_input, format_number, format_pct, format_usd, parse_number
from translations import STRINGS, t as translate
from valuation import EXAMPLE, FIELDS, SCALES, complete_saved, compute_all, validate

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "valuation.db")
CACHE_DAYS = 7

app = Flask(__name__)
# Chave só para as mensagens de aviso (flash). Pode ser trocada no .env.
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or os.urandom(16)


def open_database():
    """Cria o arquivo e as tabelas na primeira vez, e devolve a conexão do cs50."""
    if not os.path.exists(DB_PATH):
        open(DB_PATH, "w").close()
    database = SQL(f"sqlite:///{DB_PATH}")
    with open(os.path.join(BASE_DIR, "schema.sql")) as file:
        lines = [line for line in file if not line.strip().startswith("--")]
    for statement in "".join(lines).split(";"):
        if statement.strip():
            database.execute(statement)
    return database


db = open_database()


# ---------------------------------------------------------------- idioma e formatos

def current_lang():
    """Idioma escolhido (cookie gravado pelo navegador). Português é o padrão."""
    return "en" if request.cookies.get("lang") == "en" else "pt"


def t(key, **values):
    return translate(key, current_lang(), **values)


@app.context_processor
def template_helpers():
    """Funções que as telas Jinja usam para textos e números."""
    lang = current_lang()
    return {
        "t": t,
        "lang": lang,
        "strings_json": json.dumps(STRINGS[lang], ensure_ascii=False),
        "num": lambda v, d=2: format_number(v, lang, d),
        "usd": lambda v: format_usd(v, lang),
        "pct": lambda v: format_pct(v, lang),
        "diff": lambda v: format_diff(v, lang),
        "scale_unit": lambda s: t("u" + scale_key(s)),
        "shares_unit": lambda s: t("s" + scale_key(s)),
        "scale_key": scale_key,
        "display_name": display_name,
        "scales": SCALES,
    }


def scale_key(scale):
    return {1: "1", 1_000: "1e3", 1_000_000: "1e6", 1_000_000_000: "1e9"}[int(scale)]


def display_name(row):
    """Nome mostrado no idioma atual: exemplo, nome da SEC, ticker ou 'sem nome'."""
    if row.get("is_example"):
        name = t("exampleName")
    else:
        name = row.get("company_name") or row.get("ticker") or t("noName")
    copies = row.get("copies") or 0
    if copies > 1:
        name += " " + t("copyN", n=copies)
    elif copies == 1:
        name += " " + t("copySuffix")
    return name


# ---------------------------------------------------------------- leitura do formulário

def read_form(form):
    """Lê o formulário enviado. Devolve (números, textos digitados, erros, escala, empresa)."""
    lang = "en" if form.get("input_lang") == "en" else "pt"
    numbers, raw, errors = {}, {}, {}
    for name, _ in FIELDS:
        raw[name] = form.get(name, "").strip()
        try:
            numbers[name] = parse_number(raw[name], lang)
        except ValueError:
            numbers[name] = None
            errors[name] = t("eInvalid")
    for name, message in validate(numbers, t).items():
        errors.setdefault(name, message)
    try:
        scale = int(form.get("scale", 1_000_000))
    except ValueError:
        scale = 1_000_000
    if scale not in SCALES:
        scale = 1_000_000
    try:
        company = json.loads(form.get("company_json") or "{}")
    except json.JSONDecodeError:
        company = {}
    # Nome e ticker só valem se vieram de uma busca confirmada na SEC; o texto digitado
    # no campo de busca (que pode ter falhado) nunca vira nome da análise.
    if company.get("source") != "sec":
        company.pop("name", None)
        company["ticker"] = ""
    return numbers, raw, errors, scale, company


def form_page(raw=None, errors=None, scale=1_000_000, company=None, status=200):
    """Mostra a tela Nova análise (vazia ou com o que foi enviado)."""
    raw = raw or {name: "" for name, _ in FIELDS}
    if raw.get("var_dcf", "") == "" and not errors:
        raw["var_dcf"], raw["var_mult"] = "2", "15"
    return render_template("new.html", raw=raw, errors=errors or {}, scale=scale,
                           company=company or {}, fields=FIELDS), status


# ---------------------------------------------------------------- telas

@app.route("/")
def index():
    return redirect(url_for("new"))


@app.route("/new")
def new():
    """Nova análise. Com ?redo=<id>, começa com as premissas de uma análise salva."""
    redo = request.args.get("redo", type=int)
    if redo:
        rows = db.execute("SELECT * FROM analyses WHERE id = ?", redo)
        if rows:
            row = rows[0]
            inputs = json.loads(row["inputs"])
            raw = {name: format_input(inputs.get(name), current_lang()) for name, _ in FIELDS}
            company = {"search": row["ticker"] or "", "redo": True,
                       "source": "example" if row["is_example"] else "manual"}
            return form_page(raw, None, row["scale"], company)
    return form_page()


@app.route("/example")
def example():
    """Carregar exemplo: empresa FICTÍCIA, sem nenhuma chamada à SEC."""
    raw = {name: format_input(EXAMPLE[name], current_lang()) for name, _ in FIELDS}
    return form_page(raw, None, 1_000_000, {"source": "example"})


@app.route("/result", methods=["POST"])
def result():
    """Resultado calculado pelo servidor (Python), a partir do formulário."""
    session["last_form"] = request.form.to_dict()  # para o menu "Resultado" reabrir depois
    return show_result(request.form)


@app.route("/result")
def result_last():
    """Menu "Resultado": mostra o último formulário calculado, se houver."""
    if not session.get("last_form"):
        return render_template("message.html", message=t("resEmpty"), active="result")
    return show_result(session["last_form"])


def show_result(form):
    numbers, raw, errors, scale, company = read_form(form)
    if errors:
        flash(t("serverErrors"))
        return form_page(raw, errors, scale, company, 400)
    res = compute_all(numbers)
    row = {"ticker": company.get("ticker"), "company_name": company.get("name"),
           "is_example": company.get("source") == "example"}
    return render_template("result.html", res=res, scale=scale, name=display_name(row),
                           saved=None, company=company, raw=raw, fields=FIELDS,
                           input_lang=form.get("input_lang", current_lang()))


@app.route("/save", methods=["POST"])
def save():
    """Salva a análise. O servidor recalcula e grava o resultado dele."""
    numbers, raw, errors, scale, company = read_form(request.form)
    if errors:
        flash(t("serverErrors"))
        return form_page(raw, errors, scale, company, 400)
    res = compute_all(numbers)
    is_example = company.get("source") == "example"
    fiscal_year = "2025 (fictício)" if is_example else company.get("fiscal_year")
    new_id = db.execute(
        """INSERT INTO analyses (created_at, ticker, company_name, is_example, scale, inputs,
           data_snapshot, fiscal_year, price, var_dcf, var_mult, results)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        datetime.now().isoformat(timespec="seconds"), company.get("ticker") or None,
        company.get("name"), 1 if is_example else 0, scale, json.dumps(numbers),
        json.dumps(company), fiscal_year, numbers["price"], numbers["var_dcf"],
        numbers["var_mult"], json.dumps(res))
    flash(t("savedFlash"))
    return redirect(url_for("analysis", analysis_id=new_id))


@app.route("/history")
def history():
    rows = db.execute("SELECT * FROM analyses ORDER BY id DESC")
    for row in rows:
        row["results"] = json.loads(row["results"])
        row["when"] = format_datetime(row["created_at"])
    return render_template("history.html", rows=rows)


@app.route("/analysis/<int:analysis_id>")
def analysis(analysis_id):
    """Análise salva: mostra os números da época, com a data de referência."""
    rows = db.execute("SELECT * FROM analyses WHERE id = ?", analysis_id)
    if not rows:
        abort(404)
    row = rows[0]
    res = complete_saved(json.loads(row["results"]), json.loads(row["inputs"] or "{}"))
    company = json.loads(row["data_snapshot"] or "{}")
    row["when"] = format_datetime(row["created_at"])
    return render_template("result.html", res=res, scale=row["scale"], name=display_name(row),
                           saved=row, company=company, raw=None, fields=FIELDS)


@app.route("/analysis/<int:analysis_id>/duplicate", methods=["POST"])
def duplicate(analysis_id):
    rows = db.execute("SELECT * FROM analyses WHERE id = ?", analysis_id)
    if rows:
        row = rows[0]
        db.execute(
            """INSERT INTO analyses (created_at, ticker, company_name, is_example, copies, scale,
               inputs, data_snapshot, fiscal_year, price, var_dcf, var_mult, results)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            datetime.now().isoformat(timespec="seconds"), row["ticker"], row["company_name"],
            row["is_example"], row["copies"] + 1, row["scale"], row["inputs"],
            row["data_snapshot"], row["fiscal_year"], row["price"], row["var_dcf"],
            row["var_mult"], row["results"])
        flash(t("duplicatedFlash"))
    return redirect(url_for("history"))


@app.route("/analysis/<int:analysis_id>/delete", methods=["POST"])
def delete(analysis_id):
    db.execute("DELETE FROM analyses WHERE id = ?", analysis_id)
    flash(t("deletedFlash"))
    return redirect(url_for("history"))


def format_datetime(iso_text):
    """Data e hora no formato do idioma: 19/12/2026 21:30 ou 12/19/2026 9:30 PM."""
    moment = datetime.fromisoformat(iso_text)
    if current_lang() == "en":
        return moment.strftime("%m/%d/%Y %I:%M %p")
    return moment.strftime("%d/%m/%Y %H:%M")


def format_date(iso_date):
    """Só a data (AAAA-MM-DD) no formato do idioma."""
    if not iso_date:
        return "—"
    year, month, day = iso_date[:10].split("-")
    return f"{month}/{day}/{year}" if current_lang() == "en" else f"{day}/{month}/{year}"


def range_chart(res):
    """Posições (em %) do gráfico de faixas: uma barra por método, do pessimista ao
    otimista, marcador no cenário base e, se houver preço, a linha do preço."""
    scen = res["scenarios"]
    methods = [("dcf", [s["dcf"] for s in scen], [s["g"] for s in scen]),
               ("mult", [s["mult"] for s in scen], [s["multiple"] for s in scen])]
    values = [v for _, vals, _ in methods for v in vals] + ([res["price"]] if res["price"] else [])
    low, high = min(values), max(values)
    pad = (high - low or abs(high) or 1) * 0.12
    low, high = low - pad, high + pad

    def position(value):
        return (value - low) / (high - low) * 100

    rows = []
    for key, vals, premises in methods:
        a, b = min(vals[0], vals[2]), max(vals[0], vals[2])
        rows.append({"key": key, "low": a, "high": b, "base": vals[1], "low_pos": position(a),
                     "base_pos": position(vals[1]), "width": max(position(b) - position(a), 0.5),
                     "values": vals, "premises": premises,
                     "model": res.get("model") if key == "dcf" else None})
    # low/high: limites do eixo, usados pelo result.js para saber o valor sob o cursor
    return {"rows": rows, "price_pos": position(res["price"]) if res["price"] else None,
            "low": low, "high": high}


app.jinja_env.globals["format_date"] = format_date
app.jinja_env.globals["range_chart"] = range_chart


@app.errorhandler(404)
def not_found(_error):
    return render_template("message.html", message=t("notFound")), 404


# ---------------------------------------------------------------- API da busca (usada pelo JavaScript)

def is_fresh(fetched_at):
    return datetime.now() - datetime.fromisoformat(fetched_at) < timedelta(days=CACHE_DAYS)


def ticker_list():
    """Lista de empresas da SEC, guardada no banco por 7 dias."""
    rows = db.execute("SELECT data, fetched_at FROM ticker_list WHERE id = 1")
    if rows and is_fresh(rows[0]["fetched_at"]):
        return json.loads(rows[0]["data"])
    try:
        companies = sec.download_ticker_list()
    except sec.SecError:
        if rows:  # vencida, mas melhor que nada
            return json.loads(rows[0]["data"])
        raise
    db.execute("INSERT OR REPLACE INTO ticker_list (id, data, fetched_at) VALUES (1, ?, ?)",
               json.dumps(companies), datetime.now().isoformat(timespec="seconds"))
    return companies


@app.route("/api/search")
def api_search():
    """Procura empresas pelo ticker ou pelo nome: devolve até 8 para o usuário escolher."""
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"results": []})
    try:
        results = sec.search_companies(query, ticker_list())
    except sec.SecError as error:
        return jsonify({"error": str(error)}), 502
    return jsonify({"results": results})


@app.route("/api/company/<int:cik>")
def api_company(cik):
    """Dados de uma empresa: do cache (até 7 dias) ou da SEC. Se a SEC falhar e só houver
    cache vencido, usa ele com aviso."""
    ticker = request.args.get("ticker", "").upper()
    rows = db.execute("SELECT * FROM company_cache WHERE cik = ?", cik)
    cached = rows[0] if rows else None
    if cached and is_fresh(cached["fetched_at"]):
        return jsonify(company_payload(cached, "cache"))
    try:
        data = sec.fetch_company(cik)
    except sec.SecError as error:
        if cached:
            return jsonify(company_payload(cached, "stale"))
        return jsonify({"error": str(error)}), 502
    now = datetime.now().isoformat(timespec="seconds")
    db.execute("INSERT OR REPLACE INTO company_cache (cik, ticker, name, data, fetched_at) VALUES (?, ?, ?, ?, ?)",
               cik, ticker, data.get("name"), json.dumps(data), now)
    return jsonify(company_payload({"cik": cik, "ticker": ticker, "data": json.dumps(data),
                                    "fetched_at": now}, "fresh"))


def company_payload(row, status):
    data = json.loads(row["data"])
    data.update({"cik": row["cik"], "ticker": row["ticker"], "fetched_at": row["fetched_at"],
                 "cache_status": status, "fetched_label": format_datetime(row["fetched_at"])})
    return data


if __name__ == "__main__":
    app.run(debug=True)
