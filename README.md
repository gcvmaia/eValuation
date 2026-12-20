# eValuation
#### Video Demo:  https://youtu.be/f9NMYLh_Gic
#### Description:

eValuation is a Flask web app that estimates what a US company's stock is worth using two classic methods, discounted cash flow (DCF) and market multiples. It pulls the company's financial data straight from SEC filings, compares the results with the current share price, and keeps a history of saved analyses. It runs locally on your own computer, with no login and no Docker, and the whole interface is available in Portuguese and English, with a light and a dark theme.

The idea came from wanting a tool that does not hide the math. Most valuation websites just show a single "fair value" number. eValuation shows every step: the five projected cash flows, their present values, the terminal value, the enterprise value, net debt, equity value and finally the value per share. Each row of that table can be hovered (or tapped on a phone) to show, in plain words, how that number was calculated.

**How it works.** On the *New analysis* screen, the user types a ticker or a company name (for example "KO" or "Coca-Cola"). The server searches the SEC's public list of tickers and, after the user picks the right company, downloads the "company facts" from the SEC API. From the latest annual 10-K it extracts four groups of numbers: free cash flow (operating cash flow minus capital expenditures), net debt (total debt minus cash), shares outstanding, and earnings per share. Every field filled from the SEC shows a small "SEC" tag, and a panel lists the filing date, the exact XBRL tags used and any warnings, such as a financial-sector company (where DCF on free cash flow makes little sense), restricted cash, commercial paper added to debt, or a balance sheet that does not add up. The assumptions (growth rate, discount rate, terminal growth, P/E multiple and the variations for the pessimistic and optimistic scenarios) are always typed in by the user and never filled in automatically, because they are opinions, not data. A built-in example with a clearly labelled fictitious company lets anyone try the app without searching.

A live summary updates on every keystroke. The full *Result* screen shows three scenarios side by side, a value-range chart in which the value follows the cursor along each bar (together with the growth or multiple implied at that point), the year-by-year DCF table for whichever scenario is selected, and a sensitivity grid of discount rate against terminal growth with a crosshair highlight. Analyses can be saved, opened again, duplicated or deleted from the *History* screen. A saved analysis keeps the numbers of the day it was made, even if the SEC data changes later.

**Files.**

- `app.py` is the Flask server. It holds the routes for every screen, the save/open/duplicate/delete actions, and two small JSON endpoints (`/api/search` and `/api/company/<cik>`) used by the search box. It also reads the form, validates it and builds the positions for the range chart.
- `valuation.py` contains the formulas: the five-year DCF with terminal value, the multiples method, the three scenarios, the sensitivity grid and the input validation. It is the single source of truth for the results.
- `sec.py` talks to the SEC. It downloads and caches the ticker list, searches by ticker or by name, picks the right annual values from the company facts (handling alternative tags, multiple share classes and fallbacks), and runs the consistency checks that produce the warnings.
- `formatting.py` reads and writes numbers in each language's format (1.971,43 in Portuguese and 1,971.43 in English) and refuses ambiguous input instead of guessing.
- `translations.py` holds every piece of interface text in both languages. No template or script contains fixed text.
- `schema.sql` creates the three SQLite tables: `analyses` (saved work), `company_cache` (extracted SEC data, valid for 7 days) and `ticker_list`.
- `templates/` has the Jinja pages: `layout.html` (header, navigation, theme and language), `new.html`, `result.html`, `history.html` and `message.html`.
- `static/styles.css` defines the look of the app, including both themes.
- `static/app.js` handles the theme, the language switch and a translatable confirmation dialog.
- `static/form.js` powers the *New analysis* screen: the live calculation, the scale selector (units, thousands, millions, billions), the draft kept between pages and the SEC search.
- `static/result.js` adds the interactivity of the *Result* screen.
- `tests/` contains unit tests for the calculations (checked against a reference example: 177.14 per share by DCF and 100.00 by multiples) and for the SEC parsing, using a small fake JSON so they run without internet.

**Design choices.** The first decision was to keep the official calculation in Python, on the server, and only repeat it in JavaScript for the live preview. This way the saved numbers always come from one place, and the browser cannot change them. The second was to cache only the few numbers extracted from each company, not the SEC's multi-megabyte JSON files, which keeps the database tiny. Total debt was a real debate. I settled on long-term debt plus its current portion plus short-term borrowings. Commercial paper is added too, with a warning, because some companies (McDonald's, for example) already include it in long-term debt and the API alone cannot tell the cases apart. Leases are left out. For companies with several share classes, the share count is the sum of the classes on the cover of the 10-K, falling back to diluted weighted shares with a warning. I also decided that the app never runs a calculation with a hidden zero: if a required field is missing, it says so instead of guessing. Finally, only US companies and USD values are supported, because those are the ones covered by the SEC's structured data.

**How to run (macOS).**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # then put a contact e-mail in SEC_CONTACT (the SEC requires one)
flask --app app run --port 5001
```

Then open http://127.0.0.1:5001. Port 5001 is used because macOS reserves 5000 for AirPlay. Run the tests with `python -m unittest discover tests`. The virtual environment takes about 60 MB, and the SQLite database only a few kilobytes per analysis.

eValuation is a study tool, not investment advice.
