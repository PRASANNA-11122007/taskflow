// Confirm before delete
document.querySelectorAll('form[data-confirm]').forEach(f =>
  f.addEventListener('submit', e => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));
// Hide success messages after a few seconds
setTimeout(() => document.querySelectorAll('.flash.ok').forEach(m => m.remove()), 4000);

// Live updates: refresh stats and task list every 5 seconds (works for changes made in other tabs/devices)
(function () {
  const stats = document.getElementById('live-stats'), list = document.getElementById('live-list');
  if (!stats || !list) return;
  setInterval(async () => {
    if (document.hidden) return;
    try {
      const res = await fetch('/live' + location.search, { credentials: 'same-origin' });
      if (!res.ok || res.redirected) return;
      const d = await res.json();
      if (stats.innerHTML.trim() !== d.stats.trim()) stats.innerHTML = d.stats;
      if (list.innerHTML.trim() !== d.tasks.trim()) {
        list.innerHTML = d.tasks;
        list.querySelectorAll('form[data-confirm]').forEach(f =>
          f.addEventListener('submit', e => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));
      }
    } catch (e) { /* offline: try again next time */ }
  }, 5000);
})();
