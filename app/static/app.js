(() => {
  'use strict';
  const token = document.querySelector('meta[name="csrf-token"]')?.content || '';
  function protectForm(form) {
    if ((form.method || 'get').toLowerCase() !== 'post') return;
    if (new URL(form.action || location.href, location.href).origin !== location.origin) return;
    let input = form.querySelector('input[name="csrf_token"]');
    if (!input) { input = document.createElement('input'); input.type = 'hidden'; input.name = 'csrf_token'; form.appendChild(input); }
    input.value = token;
  }
  document.querySelectorAll('form').forEach(protectForm);
  const nativeSubmit = HTMLFormElement.prototype.submit;
  HTMLFormElement.prototype.submit = function () { protectForm(this); return nativeSubmit.call(this); };
  document.addEventListener('submit', e => protectForm(e.target), true);
  document.addEventListener('submit', event => {
    const form=event.target;
    if((form.method||'get').toLowerCase()!=='post')return;
    if(form.dataset.submitting==='1'){event.preventDefault();return;}
    form.dataset.submitting='1';
    setTimeout(()=>{
      if(event.defaultPrevented){delete form.dataset.submitting;return;}
      form.querySelectorAll('button[type="submit"],button:not([type])').forEach(button=>button.disabled=true);
    },0);
  },true);
  window.addEventListener('pageshow',()=>document.querySelectorAll('form[data-submitting]').forEach(form=>{
    delete form.dataset.submitting;form.querySelectorAll('button').forEach(button=>button.disabled=false);
  }));
  const nativeFetch = window.fetch.bind(window);
  window.fetch = (input, init = {}) => {
    const req = input instanceof Request ? input : null;
    const url = new URL(req ? req.url : String(input), location.href);
    if (url.origin === location.origin) {
      const headers = new Headers(init.headers || req?.headers);
      headers.set('X-Requested-With', 'XMLHttpRequest');
      if (!['GET','HEAD','OPTIONS'].includes((init.method || req?.method || 'GET').toUpperCase())) headers.set('X-CSRF-Token', token);
      init = {...init, headers};
    }
    return nativeFetch(input, init);
  };
  const overlay = document.getElementById('menuOverlay');
  const toggle = document.getElementById('menuToggle');
  function setMenu(open) {
    document.body.classList.toggle('mc-menu-open', open);
    if (overlay) overlay.hidden = !open;
    toggle?.setAttribute('aria-expanded', String(open));
    if (open) document.querySelector('.mc-sidebar a')?.focus();
  }
  toggle?.addEventListener('click', () => setMenu(!document.body.classList.contains('mc-menu-open')));
  document.getElementById('dockMenuToggle')?.addEventListener('click', () => setMenu(!document.body.classList.contains('mc-menu-open')));
  overlay?.addEventListener('click', () => setMenu(false));
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') setMenu(false);
    if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName || '')) {
      const search = document.getElementById('globalSearch');
      if (search && getComputedStyle(search).display !== 'none') { e.preventDefault(); search.focus(); }
    }
  });
  document.addEventListener('input', e => { if (e.target?.classList.contains('money')) e.target.value = e.target.value.replace(/[^0-9.,-]/g,''); });
  function onlineState() { const status = document.getElementById('connectionStatus'); if (status) status.hidden = navigator.onLine; }
  window.addEventListener('online',onlineState); window.addEventListener('offline',onlineState); onlineState();
  document.querySelectorAll('input[type="password"]').forEach(input => {
    const wrap = document.createElement('div'); wrap.className = 'mc-password-wrap';
    input.parentNode.insertBefore(wrap,input); wrap.appendChild(input);
    const button = document.createElement('button'); button.type = 'button'; button.className = 'mc-password-toggle'; button.setAttribute('aria-label','Mostrar senha'); button.innerHTML = '<i class="bi bi-eye"></i>';
    button.addEventListener('click', () => { const show = input.type==='password'; input.type = show ? 'text' : 'password'; button.setAttribute('aria-label',show?'Ocultar senha':'Mostrar senha'); button.innerHTML = show?'<i class="bi bi-eye-slash"></i>':'<i class="bi bi-eye"></i>'; });
    wrap.appendChild(button);
  });
  // Nunca armazenar páginas ou fichas de pacientes no navegador para uso offline.
  if ('serviceWorker' in navigator) window.addEventListener('load', () => navigator.serviceWorker.register('/sw.js').catch(() => {}));
})();
