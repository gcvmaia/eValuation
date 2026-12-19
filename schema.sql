-- schema.sql
-- Tabelas do banco SQLite. O app.py roda este arquivo na primeira vez que abre.

-- Análises salvas. Não expiram e não mudam quando o cache é atualizado.
CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,          -- data e hora em que foi salva (ISO)
    ticker TEXT,                       -- vazio quando os dados foram digitados à mão
    company_name TEXT,                 -- nome devolvido pela SEC, se houver
    is_example INTEGER NOT NULL DEFAULT 0,
    copies INTEGER NOT NULL DEFAULT 0, -- quantas vezes é cópia de cópia
    scale INTEGER NOT NULL,            -- 1, 1000, 1000000 ou 1000000000
    inputs TEXT NOT NULL,              -- premissas e dados usados (JSON)
    data_snapshot TEXT,                -- cópia dos dados da SEC usados na época (JSON)
    fiscal_year TEXT,                  -- ano fiscal de referência
    price REAL,
    var_dcf REAL NOT NULL,
    var_mult REAL NOT NULL,
    results TEXT NOT NULL              -- resultado calculado pelo servidor (JSON)
);

-- Cache dos dados da SEC por empresa. Vale 7 dias.
CREATE TABLE IF NOT EXISTS company_cache (
    cik INTEGER PRIMARY KEY,
    ticker TEXT,
    name TEXT,
    data TEXT NOT NULL,                -- dados já extraídos (JSON), não o arquivo inteiro
    fetched_at TEXT NOT NULL
);

-- Lista de tickers e nomes da SEC (uma linha só), para buscar pelo nome.
CREATE TABLE IF NOT EXISTS ticker_list (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    data TEXT NOT NULL,
    fetched_at TEXT NOT NULL
);
