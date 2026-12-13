(function () {
  const cards = document.querySelectorAll('.pey-codi-card[data-status-url]');
  cards.forEach(function (card) {
    const qrEl = card.querySelector('.pey-codi-qr');
    if (qrEl && qrEl.dataset.qr) {
      qrEl.textContent = 'QR CoDi listo: ' + qrEl.dataset.qr.slice(0, 48) + '...';
    }
    if (card.dataset.paid === '1') return;
    const url = card.dataset.statusUrl;
    const statusEl = card.querySelector('.pey-codi-status');
    const timer = setInterval(function () {
      fetch(url)
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) {
          if (d && d.isPaid) {
            if (statusEl) statusEl.textContent = 'Pago CoDi confirmado.';
            clearInterval(timer);
          }
        })
        .catch(function () {});
    }, 3000);
  });
})();
