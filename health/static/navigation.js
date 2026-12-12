(() => {
  const menus = document.querySelectorAll('.macro-nav details');
  const privateItems = document.querySelectorAll('[data-analytics-link]');
  function currentPage() {
    const path = location.pathname;
    const hash = location.hash;
    const links = [...document.querySelectorAll('.macro-nav a, #account-link')];
    const candidate = links.find(link => link.pathname === path && link.hash === hash)
      || (path === '/' ? links.find(link => link.hash === '#idea') : null)
      || links.find(link => link.pathname === path && !link.hash);
    for (const link of links) {
      if (link === candidate) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    }
  }
  async function access() {
    privateItems.forEach(item => { item.hidden = true; });
    if (!document.cookie.split('; ').some(item => item.startsWith('health_csrf='))) return;
    try {
      const response = await fetch('/api/analisi/accesso', { cache: 'no-store' });
      if (response.ok) privateItems.forEach(item => { item.hidden = false; });
    } catch { /* Il menu pubblico resta disponibile. */ }
  }
  for (const menu of menus) {
    menu.addEventListener('keydown', event => {
      if (event.key === 'Escape' && menu.open) {
        menu.open = false;
        menu.querySelector('summary').focus();
      }
    });
    menu.addEventListener('click', event => { if (event.target.closest('a')) menu.open = false; });
  }
  document.addEventListener('pointerdown', event => {
    for (const menu of menus) if (menu.open && !menu.contains(event.target)) menu.open = false;
  });
  window.addEventListener('hashchange', currentPage);
  window.addEventListener('health-account-change', access);
  window.addEventListener('pageshow', access);
  currentPage();
  access();
})();
