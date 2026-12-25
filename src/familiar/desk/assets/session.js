// The cloud desk uses HTTPS on both CloudFront and custom domains.
window.familiarDeskIdentity = location.protocol === 'https:' && !document.querySelector('meta[name="familiar-static-demo"]')
  ? fetch('/auth/session', {cache: 'no-store'}).then(r => r.ok ? r.json() : null).catch(() => null)
  : Promise.resolve(null);
window.familiarDeskIdentity.then(user => {
  window.familiarDeskUser = user;
  if (!user) return;
  document.documentElement.dataset.deskRole = user.role;
  if (user.role === 'reader') {
    document.querySelectorAll('[href="/desk/progress.html"],[href="/desk/correspondence.html"],[href="/desk/search-map.html"]').forEach(n => n.remove());
  }
  if (user.role === 'owner') {
    const access = document.createElement('a'); access.href = '/desk/access.html';
    access.dataset.deskLabel = 'nav_access';
    access.append(document.createElement('span'));
    access.firstChild.textContent = 'Доступ';
    if (location.pathname === access.pathname) access.setAttribute('aria-current', 'page');
    document.querySelector('#desk-more')?.prepend(access);
  }
  const more = document.querySelector('#desk-more');
  if (more) {
    const logout = document.createElement('a'); logout.href = '/auth/logout';
    logout.dataset.deskLabel = 'nav_logout';
    logout.append(document.createElement('span'));
    logout.firstChild.textContent = 'Выйти / Sign out';
    more.querySelector('.desk-colophon').before(logout);
  }
});
