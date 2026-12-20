# eValuation

Projeto final do CS50.

#### Video Demo: https://youtu.be/f9NMYLh_Gic

Aplicação web local que estima o valor de uma empresa americana por dois métodos, DCF e
múltiplos de mercado, compara com o preço atual da ação e guarda o histórico de análises.
Roda no seu computador, sem login e sem Docker.

## Como rodar (macOS)

```bash
cd evaluation
python3 -m venv .venv            # cria o ambiente isolado (só na primeira vez)
source .venv/bin/activate        # liga o ambiente
pip install -r requirements.txt  # instala Flask, cs50, requests e python-dotenv
cp .env.example .env             # depois coloque seu contato em SEC_CONTACT
flask --app app run --port 5001  # abre em http://127.0.0.1:5001
```

Nas próximas vezes, só `source .venv/bin/activate` e `flask --app app run --port 5001`.
A porta 5001 evita a 5000, que o macOS usa para o AirPlay.
Para conferir as contas: `python -m unittest discover tests`.

## Espaço em disco

- `.venv/` (bibliotecas Python): cerca de 60 MB. Para apagar tudo, basta apagar a pasta.
- `valuation.db` (SQLite): poucos KB por análise. O cache guarda só os números já extraídos
  de cada empresa (não o arquivo inteiro da SEC, que tem vários MB), mais a lista de tickers (~1 MB).

## Arquivos

| Arquivo | O que faz |
|---|---|
| `app.py` | Servidor Flask: rotas das telas, salvar/abrir/duplicar/apagar, API de busca e cache. |
| `valuation.py` | Fórmulas do DCF, múltiplos, cenários e sensibilidade. É a fonte da verdade. |
| `sec.py` | Busca na API da SEC, acha a empresa por ticker ou nome, lê os tags e faz as verificações. |
| `formatting.py` | Lê e escreve números no formato de cada idioma (1.971,43 / 1,971.43). |
| `translations.py` | Todos os textos da interface em português e inglês. |
| `schema.sql` | Tabelas `analyses`, `company_cache` e `ticker_list`. |
| `templates/` | Telas Jinja: `layout`, `new` (Nova análise), `result`, `history`, `message`. |
| `static/styles.css` | Aparência, tema claro e noturno. |
| `static/app.js` | Tema, idioma e caixa de confirmação, em todas as telas. |
| `static/form.js` | Nova análise: cálculo ao vivo, escala, rascunho e busca na SEC. |
| `tests/` | Testes do cálculo (exemplo de referência) e da leitura da SEC. |

## Suposições e pendências

- Nomes das tabelas em inglês (`analyses`, `company_cache`) por causa da regra de nomes no código.
- Dívida total = dívida de longo prazo + parcela de curto prazo + empréstimos de curto prazo
  (commercial paper). Arrendamentos (leases) não entram.
- Empresas com várias classes de ação: soma as classes da capa do 10-K.
- Busca por nome usa a lista pública de tickers da SEC; empresas sem ticker não aparecem.
- O cálculo ao vivo é em JavaScript; ao ver o resultado completo ou salvar, vale o do Python.
