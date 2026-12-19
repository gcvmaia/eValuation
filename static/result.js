// result.js
// Interatividade da tela Resultado:
// - gráfico de faixas: o valor segue o cursor (ou o dedo) ao longo de cada barra;
//   clique ou Enter fixa, arrastar move, setas movem;
// - cenários: passar o cursor marca o cenário no gráfico; clicar troca a tabela ano a ano;
// - tabela ano a ano e sensibilidade: a linha/célula sob o cursor mostra a conta.

(function () {
  const locale = window.LANG === 'pt' ? 'pt-BR' : 'en-US';
  const usd = (v) => new Intl.NumberFormat(locale, { style: 'currency', currency: 'USD' }).format(v);
  const num = (v, d) => new Intl.NumberFormat(locale, { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);

  // DCF por ação (mesma conta do valuation.py). g, r e gt em %.
  function dcfPerShare(m, g) {
    let sum = 0, cash = m.fcf;
    const r = m.r / 100;
    for (let year = 1; year <= 5; year++) {
      cash *= 1 + g / 100;
      sum += cash / (1 + r) ** year;
    }
    const terminal = cash * (1 + m.gt / 100) / (r - m.gt / 100);
    return (sum + terminal / (1 + r) ** 5 - m.debt) / m.shares;
  }

  // Crescimento que dá exatamente esse valor: busca binária entre o pessimista e o otimista
  // (o DCF anda sempre no mesmo sentido quando o crescimento muda)
  function exactGrowth(m, value, gLow, gHigh) {
    let a = gLow, b = gHigh;
    const rising = dcfPerShare(m, b) >= dcfPerShare(m, a);
    for (let i = 0; i < 80; i++) {
      const mid = (a + b) / 2;
      if ((dcfPerShare(m, mid) < value) === rising) a = mid; else b = mid;
    }
    return (a + b) / 2;
  }

  // Sem o modelo (não deveria acontecer): interpolação linear entre os três cenários
  function premiseAt(value, values, premises) {
    const points = values.map((v, i) => [v, premises[i]]).sort((a, b) => a[0] - b[0]);
    for (let i = 0; i < points.length - 1; i++) {
      const [v1, p1] = points[i], [v2, p2] = points[i + 1];
      if (value >= v1 && value <= v2) return v2 === v1 ? p1 : p1 + (p2 - p1) * (value - v1) / (v2 - v1);
    }
    return null;
  }

  function setup(track) {
    const lo = Number(track.dataset.lo), hi = Number(track.dataset.hi);
    const values = JSON.parse(track.dataset.vals);
    const premises = JSON.parse(track.dataset.premises);
    const price = track.dataset.price ? Number(track.dataset.price) : null;
    const isDcf = track.dataset.key === 'dcf';
    const model = track.dataset.model ? JSON.parse(track.dataset.model) : null;
    const growthAt = (value) => model
      ? exactGrowth(model, value, Math.min(...premises), Math.max(...premises))
      : premiseAt(value, values, premises);
    const cursor = track.querySelector('.hcur');
    const tip = track.querySelector('.tip');
    const bar = track.querySelector('.bar');
    const minV = Math.min(...values), maxV = Math.max(...values);
    let pinned = false;
    let pct = (values[1] - lo) / (hi - lo); // começa no cenário base

    function show(fraction) {
      pct = Math.min(1, Math.max(0, fraction));
      const value = lo + pct * (hi - lo);
      const inside = value >= minV && value <= maxV;
      const parts = [usd(value)];
      if (price) {
        // O sinal vem do número já arredondado, como aparece na tela
        const shown = Math.round((value - price) / price * 1000) / 10;
        parts.push(shown === 0 ? t('equal')
          : (shown > 0 ? '+' : '−') + num(Math.abs(shown), 1) + '% ' + (shown > 0 ? t('above') : t('below')));
      }
      if (isDcf && inside) {
        parts.push(t('impliedGrowth', { v: num(growthAt(value), 1) + '%' }));
      } else if (!isDcf) {
        // Múltiplo implícito é exato: valor / LPA
        const eps = values[1] / premises[1];
        if (eps) parts.push(t('impliedMultiple', { v: num(value / eps, 1) }));
      }
      if (!inside) parts.push(t('outsideRange'));
      tip.textContent = parts.join(' · ');
      cursor.style.left = pct * 100 + '%';
      cursor.hidden = tip.hidden = false;
      // Dica centrada no cursor, mas sem sair do gráfico (no celular ela é larga)
      const width = track.clientWidth, tipWidth = tip.offsetWidth;
      const x = Math.max(-track.offsetLeft, Math.min(width - tipWidth, pct * width - tipWidth / 2));
      tip.style.left = x + 'px';
      tip.style.transform = 'none';
      bar.classList.toggle('hot', inside);
      track.setAttribute('aria-valuenow', value.toFixed(2));
      track.setAttribute('aria-valuetext', tip.textContent);
    }
    function hide() {
      if (pinned) return;
      cursor.hidden = tip.hidden = true;
      bar.classList.remove('hot');
    }
    const fractionAt = (event) => {
      const box = track.getBoundingClientRect();
      return (event.clientX - box.left) / box.width;
    };

    // Arrastar (dedo ou mouse com o botão apertado) também move o valor
    let dragging = false;
    track.addEventListener('pointermove', (event) => { if (!pinned || dragging) show(fractionAt(event)); });
    track.addEventListener('pointerleave', () => { if (!dragging) hide(); });
    track.addEventListener('pointerdown', (event) => {
      // Toque no celular: mostra e fixa; clique de novo no mesmo lugar solta
      pinned = !pinned || event.pointerType === 'touch';
      track.classList.toggle('pinned', pinned);
      dragging = true;
      try { track.setPointerCapture(event.pointerId); } catch (e) { /* navegador antigo */ }
      show(fractionAt(event));
    });
    const stopDrag = () => { dragging = false; };
    track.addEventListener('pointerup', stopDrag);
    track.addEventListener('pointercancel', stopDrag);
    track.addEventListener('keydown', (event) => {
      const step = event.shiftKey ? 0.1 : 0.01;
      if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
        event.preventDefault();
        show(pct + (event.key === 'ArrowRight' ? step : -step));
      } else if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        pinned = !pinned;
        track.classList.toggle('pinned', pinned);
        show(pct);
      } else if (event.key === 'Escape') {
        pinned = false;
        track.classList.remove('pinned');
        hide();
      }
    });
    track.addEventListener('focus', () => show(pct));
    // Usado pelos cartões de cenário: mostra (e fixa, se pedido) um valor específico
    track.focusValue = (value, pin) => {
      pinned = !!pin;
      track.classList.toggle('pinned', pinned);
      show((value - lo) / (hi - lo));
    };
    track.release = () => { pinned = false; track.classList.remove('pinned'); hide(); };
    track.addEventListener('blur', () => { pinned = false; track.classList.remove('pinned'); hide(); });
  }

  // Tela de toque (sem cursor): troca as dicas "passe o cursor" por "toque"
  if (window.matchMedia && window.matchMedia('(hover: none)').matches) {
    document.querySelectorAll('[data-touch]').forEach((el) => {
      el.textContent = el.dataset.touch;
      if (el.dataset.hint) el.dataset.hint = el.dataset.touch;
    });
  }

  const tracks = [...document.querySelectorAll('.track[data-vals]')];
  tracks.forEach(setup);
  const trackFor = (key) => tracks.find((tr) => tr.dataset.key === key);

  // ---- Cartões de cenário
  const cards = [...document.querySelectorAll('.sc[data-scen]')];
  let selected = 1; // base
  let chosen = false; // a pessoa já clicou num cenário?
  function markOnChart(card, pin) {
    const dcf = trackFor('dcf'), mult = trackFor('mult');
    if (dcf) dcf.focusValue(Number(card.dataset.dcf), pin);
    if (mult) mult.focusValue(Number(card.dataset.mult), pin);
  }
  function select(index) {
    const body = document.querySelector(`.inter tbody[data-scen="${index}"]`);
    selected = index;
    cards.forEach((c, i) => {
      c.classList.toggle('sel', i === index);
      c.setAttribute('aria-pressed', i === index ? 'true' : 'false');
    });
    if (body) {
      document.querySelectorAll('.inter tbody').forEach((b) => { b.hidden = b !== body; });
      document.getElementById('interScen').textContent = '(' + body.dataset.label + ')';
    }
    markOnChart(cards[index], true);
  }
  cards.forEach((card, i) => {
    card.addEventListener('pointerenter', () => markOnChart(card, false));
    card.addEventListener('pointerleave', () => {
      if (chosen) markOnChart(cards[selected], true);
      else tracks.forEach((tr) => tr.release());
    });
    card.addEventListener('click', () => { chosen = true; select(i); });
  });

  // ---- Legendas que explicam a conta (tabela ano a ano e sensibilidade)
  function explainOn(cell, box) {
    box.textContent = cell.dataset.explain;
    box.classList.add('on');
  }
  function explainOff(box) {
    box.textContent = box.dataset.hint;
    box.classList.remove('on');
  }

  const interBox = document.getElementById('interExplain');
  document.querySelectorAll('.inter tbody tr[data-explain]').forEach((row) => {
    row.tabIndex = 0;
    row.addEventListener('pointerenter', () => explainOn(row, interBox));
    row.addEventListener('focus', () => explainOn(row, interBox));
    row.addEventListener('pointerleave', () => explainOff(interBox));
    row.addEventListener('blur', () => explainOff(interBox));
  });

  // Sensibilidade: destaca a linha e a coluna da célula (efeito de mira)
  const sensBox = document.getElementById('sensExplain');
  const sens = document.querySelector('.sens');
  function crosshair(cell) {
    sens.querySelectorAll('.hl, .hot').forEach((el) => el.classList.remove('hl', 'hot'));
    if (!cell) return;
    const { row, col } = cell.dataset;
    sens.querySelectorAll(`[data-row="${row}"], [data-col="${col}"]`).forEach((el) => el.classList.add('hl'));
    cell.classList.add('hot');
  }
  sens.querySelectorAll('td[data-explain]').forEach((cell) => {
    const on = () => { crosshair(cell); explainOn(cell, sensBox); };
    const off = () => { crosshair(null); explainOff(sensBox); };
    cell.addEventListener('pointerenter', on);
    cell.addEventListener('focus', on);
    cell.addEventListener('pointerleave', off);
    cell.addEventListener('blur', off);
  });
})();
