// form.js
// Tela Nova análise: lê os campos, recalcula o resumo ao vivo (a conta oficial é a do
// Python, em valuation.py), converte a escala, busca na SEC pelo servidor e guarda um
// rascunho para o formulário não se perder ao trocar de tela ou de idioma.

(function () {
  const $ = (id) => document.getElementById(id);
  const form = $('analysisForm');
  const LANG = window.LANG;
  const locale = LANG === 'pt' ? 'pt-BR' : 'en-US';

  // Campos: unidade, se é obrigatório e se muda com a escala
  const FIELDS = [
    { id: 'fcf', unit: 'money', required: true, scaled: true, data: true },
    { id: 'g', unit: 'pctYear', required: true },
    { id: 'r', unit: 'pctYear', required: true },
    { id: 'gt', unit: 'pctYear', required: true },
    { id: 'debt', unit: 'money', required: true, scaled: true, data: true },
    { id: 'shares', unit: 'shares', required: true, scaled: true, data: true },
    { id: 'eps', unit: 'perShare', required: true, data: true },
    { id: 'mult', unit: 'times', required: true },
    { id: 'price', unit: 'perShare', required: false },
    { id: 'var_dcf', unit: 'pp', required: true, start: '2' },
    { id: 'var_mult', unit: 'pct', required: true, start: '15' }
  ];
  const SCALE_KEYS = { 1: '1', 1000: '1e3', 1000000: '1e6', 1000000000: '1e9' };
  const EPSILON = 1e-9;

  let scale = Number($('scale').value);
  let company = JSON.parse($('company_json').value || '{}');
  let sources = {}; // campo -> 'sec' | 'example' | 'adjusted'
  const openHelp = {};

  // ------------------------------------------------------------ números
  function parseNum(text, lang) {
    let s = String(text || '').replace(/[\s%$]/g, '').replace(/^US/, '');
    if (s === '') return null;
    if ((lang || LANG) === 'pt') {
      if (!s.includes(',') && /^-?\d+\.(\d{1,2}|\d{4,})$/.test(s)) return parseFloat(s);
      s = s.replace(/\./g, '').replace(',', '.');
    } else {
      if (/,\d{0,2}$|,\d{4,}/.test(s)) return NaN; // "10,5" no inglês: recusa
      s = s.replace(/,/g, '');
    }
    if (!/^-?(\d+\.?\d*|\.\d+)$/.test(s)) return NaN;
    return parseFloat(s);
  }
  const fmt = (v, d = 2) => new Intl.NumberFormat(locale, { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
  const fmtInput = (v) => new Intl.NumberFormat(locale, { maximumFractionDigits: 12 }).format(Number(v.toPrecision(12)));
  const fmtUsd = (v) => new Intl.NumberFormat(locale, { style: 'currency', currency: 'USD' }).format(v);
  const fmtDiff = (d) => (d > 0 ? '+' : d < 0 ? '−' : '') + fmt(Math.abs(d) * 100, 1) + '%';
  const moneyUnit = () => t('u' + SCALE_KEYS[scale]);
  const sharesUnit = () => t('s' + SCALE_KEYS[scale]);
  const label = (id) => t('f_' + id.replace('var_dcf', 'varDcf').replace('var_mult', 'varMult'));

  // ------------------------------------------------------------ cálculo (cópia do valuation.py)
  function dcfPerShare(fcf, g, r, gt, debt, shares) {
    let sum = 0, cash = fcf;
    for (let year = 1; year <= 5; year++) {
      cash = fcf * Math.pow(1 + g, year);
      sum += cash / Math.pow(1 + r, year);
    }
    const terminal = cash * (1 + gt) / (r - gt);
    return (sum + terminal / Math.pow(1 + r, 5) - debt) / shares;
  }

  function readFields() {
    const n = {}, errors = {};
    FIELDS.forEach((f) => {
      n[f.id] = parseNum($(f.id).value);
      if (Number.isNaN(n[f.id])) errors[f.id] = t('eInvalid');
    });
    const ok = (id) => Number.isFinite(n[id]) && !errors[id];
    if (ok('r') && ok('gt') && n.r - n.gt <= EPSILON) errors.gt = t('eRgt');
    if (ok('shares') && n.shares <= 0) errors.shares = t('eShares');
    if (ok('var_dcf') && n.var_dcf < 0) errors.var_dcf = t('eVarNeg');
    if (ok('var_mult') && (n.var_mult < 0 || n.var_mult >= 100)) errors.var_mult = t('eVarMult');
    if (ok('price') && n.price <= 0) errors.price = t('eInvalid');
    return { n, errors, ok: (id) => Number.isFinite(n[id]) && !errors[id] };
  }

  // ------------------------------------------------------------ desenho da tela
  function render() {
    // Exemplo só vale enquanto algum dado ainda é do exemplo; depois vira digitado
    if (company.source === 'example' && !FIELDS.some((f) => sources[f.id] === 'example')) company = { source: 'manual' };
    $('exampleInfo').hidden = company.source !== 'example';
    const { n, errors, ok } = readFields();
    const started = FIELDS.some((f) => f.start === undefined && $(f.id).value.trim() !== '');
    FIELDS.forEach((f) => {
      const empty = f.required && $(f.id).value.trim() === '';
      const missingAtSec = company.source === 'sec' && (company.missing || []).includes(f.id) && empty;
      $('err-' + f.id).textContent = errors[f.id] || '';
      $('w-' + f.id).classList.toggle('bad', !!errors[f.id]);
      $('need-' + f.id).textContent = missingAtSec ? t('missingField') : started && empty ? t('required') : '';
      $('w-' + f.id).classList.toggle('need', (started || missingAtSec) && empty);
      $('u-' + f.id).textContent = f.unit === 'money' ? moneyUnit() : f.unit === 'shares' ? sharesUnit() : t(f.unit);
      const tag = $('tag-' + f.id);
      const src = sources[f.id];
      tag.textContent = src === 'sec' ? t('tagSec') : src === 'example' ? t('tagExample') : src === 'adjusted' ? t('tagAdjusted') : '';
      tag.className = 'tag' + (src === 'adjusted' ? ' adj' : src === 'sec' ? ' sec' : '');
      $('help-' + f.id).hidden = !openHelp[f.id];
      document.querySelector(`[data-help="${f.id}"]`).setAttribute('aria-expanded', openHelp[f.id] ? 'true' : 'false');
    });

    // Resumo: cada método aparece assim que os campos dele estão completos
    const dcfOk = ['fcf', 'g', 'r', 'gt', 'debt', 'shares'].every(ok);
    const multOk = ['eps', 'mult'].every(ok);
    const price = ok('price') ? n.price : null;
    const dcf = dcfOk ? dcfPerShare(n.fcf, n.g / 100, n.r / 100, n.gt / 100, n.debt, n.shares) : null;
    const mult = multOk ? n.eps * n.mult : null;
    showMetric($('sumDcf'), dcf, price);
    showMetric($('sumMult'), mult, price);
    $('sumPrice').textContent = price ? fmtUsd(price) : '—';

    const allOk = FIELDS.every((f) => !errors[f.id] && (!f.required || Number.isFinite(n[f.id])));
    $('saveBtn').disabled = !allOk;
    $('saveHint').textContent = allOk ? '' : t('saveHint');

    const bar = $('mbar');
    bar.classList.add('on');
    document.body.classList.add('hasbar');
    bar.innerHTML = '';
    [['DCF', dcf], [t('multTitle'), mult]].forEach(([name, value]) => {
      const span = document.createElement('span');
      span.textContent = name + ' ';
      const b = document.createElement('b');
      b.textContent = value === null ? '—' : fmtUsd(value);
      span.appendChild(b);
      bar.appendChild(span);
    });

    syncCompany();
    saveDraft();
  }

  function showMetric(box, value, price) {
    box.innerHTML = '';
    if (value === null) {
      box.innerHTML = '<div class="empty small"></div>';
      box.firstChild.textContent = t('fillFields');
      return;
    }
    const v = document.createElement('div');
    v.className = 'v';
    v.textContent = fmtUsd(value);
    box.appendChild(v);
    if (price) {
      const d = (value - price) / price;
      const s = document.createElement('span');
      const shown = Math.round(d * 1000) / 10; // como aparece na tela (1 casa)
      s.className = 'diff ' + (shown > 0 ? 'up' : shown < 0 ? 'down' : '');
      s.textContent = shown === 0 ? t('equal') : fmtDiff(d) + ' ' + (shown > 0 ? t('above') : t('below'));
      box.appendChild(s);
    }
  }

  // Guarda no campo escondido o que veio da SEC e o que foi ajustado à mão
  function syncCompany() {
    company.adjusted = Object.keys(sources).filter((k) => sources[k] === 'adjusted');
    $('company_json').value = JSON.stringify(company);
  }

  // ------------------------------------------------------------ rascunho (sessionStorage, em try/catch)
  function saveDraft() {
    const values = {};
    FIELDS.forEach((f) => { values[f.id] = $(f.id).value; });
    try {
      sessionStorage.setItem('lv.draft', JSON.stringify({ lang: LANG, values, scale, ticker: $('ticker').value, company, sources }));
    } catch (e) { /* sem armazenamento: o formulário só não é lembrado */ }
  }
  function loadDraft() {
    try { return JSON.parse(sessionStorage.getItem('lv.draft') || 'null'); } catch (e) { return null; }
  }
  function clearDraft() {
    try { sessionStorage.removeItem('lv.draft'); } catch (e) { /* nada */ }
  }

  function restoreDraft(draft) {
    FIELDS.forEach((f) => {
      const text = draft.values[f.id] || '';
      const v = parseNum(text, draft.lang);
      // Converte o formato do número se o idioma mudou desde o rascunho
      $(f.id).value = draft.lang !== LANG && Number.isFinite(v) ? fmtInput(v) : text;
    });
    scale = draft.scale;
    $('scale').value = String(scale);
    $('ticker').value = draft.ticker || '';
    company = draft.company || {};
    sources = draft.sources || {};
    $('exampleInfo').hidden = company.source !== 'example';
    if (company.source === 'sec') showCompanyInfo(company);
  }

  // ------------------------------------------------------------ busca na SEC (pelo servidor Flask)
  function setTickerError(key) { $('tickerErr').textContent = key ? t(key) : ''; }

  async function startSearch() {
    const query = $('ticker').value.trim();
    setTickerError('');
    $('matches').innerHTML = '';
    if (!query) { setTickerError('searchEmpty'); return; }
    $('companyInfo').innerHTML = ''; // o painel anterior some até a nova empresa chegar
    const adjusted = Object.values(sources).filter((s) => s === 'adjusted').length;
    if (adjusted && !(await ask(t('overwriteTitle'), t('overwriteText', { n: adjusted }), t('confirmOverwrite')))) {
      if (company.source === 'sec') showCompanyInfo(company);
      return;
    }

    $('spin').hidden = false;
    try {
      const response = await fetch('/api/search?q=' + encodeURIComponent(query));
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || response.status);
      const results = data.results;
      if (!results.length) { setTickerError('noMatch'); return; }
      // Ticker exato ou só uma empresa: busca direto. Senão, mostra a lista para escolher.
      if (results.length === 1 || results[0].ticker === query.toUpperCase()) {
        await loadCompany(results[0]);
      } else {
        showMatches(results);
      }
    } catch (error) {
      showFailure(error.message);
    } finally {
      $('spin').hidden = true;
    }
  }

  function showMatches(results) {
    const box = $('matches');
    box.innerHTML = '';
    const p = document.createElement('p');
    p.textContent = t('pickCompany');
    box.appendChild(p);
    results.forEach((c) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'match';
      const b = document.createElement('b');
      b.textContent = c.ticker;
      const s = document.createElement('span');
      s.textContent = c.name;
      button.append(b, s);
      button.addEventListener('click', async () => {
        box.innerHTML = '';
        $('spin').hidden = false;
        try { await loadCompany(c); } catch (error) { showFailure(error.message); } finally { $('spin').hidden = true; }
      });
      box.appendChild(button);
    });
  }

  function showFailure(message) {
    const info = $('companyInfo');
    info.innerHTML = '<p class="warn"></p>';
    info.firstChild.textContent = t('fetchFail', { e: message });
  }

  async function loadCompany(match) {
    $('ticker').value = match.ticker;
    const response = await fetch('/api/company/' + match.cik + '?ticker=' + encodeURIComponent(match.ticker));
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || response.status);
    if (data.no_data) {
      company = { source: 'manual', name: data.name, ticker: match.ticker };
      const info = $('companyInfo');
      info.innerHTML = '<p class="warn"></p>';
      info.firstChild.textContent = (data.name ? data.name + ': ' : '') + t('noData');
      render();
      return;
    }
    company = Object.assign({ source: 'sec' }, data);
    $('exampleInfo').hidden = true;
    // Preenche os quatro dados, convertidos para a escala escolhida; premissas ficam como estão
    sources = {};
    FIELDS.filter((f) => f.data).forEach((f) => {
      const value = data.values[f.id];
      if (value === null || value === undefined) {
        $(f.id).value = '';
      } else {
        $(f.id).value = fmtInput(f.scaled ? value / scale : value);
        sources[f.id] = 'sec';
      }
    });
    showCompanyInfo(company);
    render();
  }

  // Painel com nome, ano fiscal, entrega, formulário, contas usadas e verificações
  function showCompanyInfo(c) {
    const info = $('companyInfo');
    info.innerHTML = '';
    const dl = document.createElement('dl');
    const items = [
      [t('secName'), c.name], [t('fiscalYear'), c.fiscal_year], [t('filed'), formatDate(c.filed)], [t('formType'), c.form],
      [t('sector'), c.sic_description]
    ];
    items.forEach(([k, v]) => {
      const div = document.createElement('div');
      const dt = document.createElement('dt'); dt.textContent = k;
      const dd = document.createElement('dd'); dd.textContent = v || '—';
      div.append(dt, dd);
      dl.appendChild(div);
    });
    info.appendChild(dl);

    const status = document.createElement('p');
    status.className = c.cache_status === 'stale' ? 'warn' : 'muted';
    status.textContent = c.cache_status === 'stale' ? t('staleCache', { d: c.fetched_label })
      : c.cache_status === 'cache' ? t('fromCache', { d: c.fetched_label }) : t('freshData');
    info.appendChild(status);

    const lines = [];
    const p = c.parts || {};
    const usd = (v) => (v === null || v === undefined ? '—' : fmt(v / scale) + ' ' + moneyUnit());
    if (p.ocf !== null && p.capex !== null) lines.push(t('fcfParts', { a: usd(p.ocf), b: usd(p.capex), c: usd(p.ocf - p.capex) }));
    if (p.total_debt !== null && p.cash !== null) lines.push(t('debtParts', { d: usd(p.total_debt), c: usd(p.cash), n: usd(p.total_debt - p.cash) }));
    const tags = Object.entries(c.tags || {}).map(([k, v]) => v).join(', ');
    if (tags) lines.push(t('tagUsed') + ': ' + tags);

    const checks = (c.warnings || []).map((w) => {
      if (w.key === 'wBalance') return t('wBalance', { p: fmt(w.pct, 1) + '%' });
      if (w.key === 'wDiverge') return t('wDiverge', { f: w.tag, d: formatDate(w.filed) });
      if (w.key === 'wCommercialPaper') return t('wCommercialPaper', { v: usd(w.value) });
      if (w.key === 'wMissing') return t('wMissing', { f: w.fields.map(label).join(', ') });
      return t(w.key);
    });

    const list = document.createElement('ul');
    lines.forEach((text) => { const li = document.createElement('li'); li.textContent = text; list.appendChild(li); });
    checks.forEach((text) => { const li = document.createElement('li'); li.className = 'warn'; li.textContent = text; list.appendChild(li); });
    info.appendChild(list);
  }

  function formatDate(iso) {
    if (!iso) return '—';
    const [y, m, d] = iso.slice(0, 10).split('-');
    return LANG === 'en' ? `${m}/${d}/${y}` : `${d}/${m}/${y}`;
  }

  // ------------------------------------------------------------ eventos
  form.addEventListener('input', (event) => {
    const f = FIELDS.find((x) => x.id === event.target.id);
    if (f && (sources[f.id] === 'sec' || sources[f.id] === 'example')) sources[f.id] = 'adjusted';
    if (event.target.id === 'ticker') setTickerError('');
    render();
  });

  // Ao sair de um campo, reescreve o número no formato do idioma
  form.addEventListener('focusout', (event) => {
    const f = FIELDS.find((x) => x.id === event.target.id);
    if (!f) return;
    const v = parseNum(event.target.value);
    if (Number.isFinite(v)) { event.target.value = fmtInput(v); saveDraft(); }
  });

  // Troca de escala: converte os valores já preenchidos para manter o significado
  $('scale').addEventListener('change', () => {
    const next = Number($('scale').value);
    FIELDS.filter((f) => f.scaled).forEach((f) => {
      const v = parseNum($(f.id).value);
      if (Number.isFinite(v)) $(f.id).value = fmtInput(v * scale / next);
    });
    scale = next;
    if (company.source === 'sec') showCompanyInfo(company);
    render();
  });

  document.querySelectorAll('[data-help]').forEach((button) => {
    button.addEventListener('click', () => { openHelp[button.dataset.help] = !openHelp[button.dataset.help]; render(); });
  });

  $('fetchBtn').addEventListener('click', startSearch);
  $('ticker').addEventListener('keydown', (event) => {
    if (event.key === 'Enter') { event.preventDefault(); startSearch(); }
  });
  $('clearBtn').addEventListener('click', clearDraft);
  $('exampleBtn').addEventListener('click', clearDraft);
  $('mbar').addEventListener('click', () => $('summary').scrollIntoView({ block: 'start' }));

  // Menu "Resultado" nesta tela: calcula o formulário atual
  $('navResult').addEventListener('click', (event) => { event.preventDefault(); form.requestSubmit($('resultBtn')); });

  // ------------------------------------------------------------ início
  const draft = form.dataset.restore === '1' ? loadDraft() : null;
  if (draft) {
    restoreDraft(draft);
  } else if (company.source === 'sec') {
    // Voltou do servidor com erro: refaz as marcas SEC/ajustado e o painel da empresa
    FIELDS.filter((f) => f.data && company.values && company.values[f.id] != null).forEach((f) => {
      sources[f.id] = (company.adjusted || []).includes(f.id) ? 'adjusted' : 'sec';
    });
    showCompanyInfo(company);
  } else if (form.dataset.source === 'example') {
    FIELDS.filter((f) => f.data).forEach((f) => { sources[f.id] = 'example'; });
    company = { source: 'example' };
  }
  render();
  // "Refazer com dados novos": busca de novo os dados da empresa salva
  if (form.dataset.redo === '1' && $('ticker').value.trim()) startSearch();
})();
