// app.js
// Comportamento comum a todas as telas: tema claro/noturno, troca de idioma e a
// caixa de confirmação (o confirm() do navegador é feio e não dá para traduzir).

(function () {
  const $ = (id) => document.getElementById(id);
  const t = (key, values) => {
    let text = (window.STRINGS && window.STRINGS[key]) || key;
    Object.entries(values || {}).forEach(([k, v]) => { text = text.replace('{' + k + '}', v); });
    return text;
  };
  window.t = t;

  // Guarda e lê preferências sempre dentro de try/catch
  window.store = {
    get(key, fallback) { try { const v = localStorage.getItem(key); return v === null ? fallback : v; } catch (e) { return fallback; } },
    set(key, value) { try { localStorage.setItem(key, value); } catch (e) { /* sem armazenamento */ } }
  };

  // ---- Tema
  const icons = {
    moon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>',
    sun: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
  };
  function drawThemeButton() {
    const dark = document.documentElement.getAttribute('data-mode') === 'dark';
    const label = dark ? t('themeToLight') : t('themeToDark');
    $('themeBtn').innerHTML = (dark ? icons.sun : icons.moon) + '<span class="lbl"></span>';
    $('themeBtn').querySelector('.lbl').textContent = label;
    $('themeBtn').setAttribute('aria-label', label);
  }
  $('themeBtn').addEventListener('click', () => {
    const next = document.documentElement.getAttribute('data-mode') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-mode', next);
    store.set('lv.theme', next);
    drawThemeButton();
  });
  drawThemeButton();

  // ---- Idioma: lembra no navegador e avisa o servidor por cookie, depois recarrega
  $('langBtn').addEventListener('click', () => {
    const next = window.LANG === 'pt' ? 'en' : 'pt';
    store.set('lv.lang', next);
    document.cookie = 'lang=' + next + ';path=/;max-age=31536000;samesite=lax';
    if (window.beforeLangChange) window.beforeLangChange();
    location.reload();
  });

  // ---- Caixa de confirmação
  window.ask = function (title, text, yesLabel) {
    return new Promise((resolve) => {
      const dlg = $('dlg');
      $('dlgTitle').textContent = title;
      $('dlgText').textContent = text;
      $('dlgYes').textContent = yesLabel;
      const done = (value) => { dlg.close(); resolve(value); };
      $('dlgYes').onclick = () => done(true);
      $('dlgNo').onclick = () => done(false);
      dlg.oncancel = () => resolve(false);
      dlg.showModal();
    });
  };

  // Formulários com data-confirm (ex.: Apagar) pedem confirmação antes de enviar
  document.querySelectorAll('form[data-confirm]').forEach((form) => {
    form.addEventListener('submit', async (event) => {
      if (form.dataset.confirmed) return;
      event.preventDefault();
      const ok = await ask(form.dataset.confirmTitle, form.dataset.confirm, form.dataset.confirmYes);
      if (ok) { form.dataset.confirmed = '1'; form.submit(); }
    });
  });
})();
