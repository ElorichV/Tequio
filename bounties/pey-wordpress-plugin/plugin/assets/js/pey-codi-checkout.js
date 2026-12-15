(function () {
  const cards = document.querySelectorAll('.pey-codi-card[data-status-url]');
  cards.forEach(function (card) {
    const qrEl = card.querySelector('.pey-codi-qr');
    if (qrEl && qrEl.dataset.qr) {
      const qrData = qrEl.dataset.qr;
      qrEl.innerHTML = '';
      const img = document.createElement('img');
      img.src = 'https://api.qrserver.com/v1/create-qr-code/?size=260x260&ecc=M&margin=10&data=' + encodeURIComponent(qrData);
      img.alt = 'Codigo QR CoDi';
      img.width = 260;
      img.height = 260;
      img.style.cssText = 'display:block;margin:12px auto;background:#fff;padding:8px;border:1px solid #d7e3dc;border-radius:10px;';
      img.onerror = function () {
        qrEl.textContent = qrData;
      };
      const hint = document.createElement('p');
      hint.textContent = 'Escanea este codigo QR desde la app de tu banco en la seccion CoDi.';
      hint.style.cssText = 'text-align:center;font-size:0.9em;margin:6px 0 0;color:#475569;';
      qrEl.appendChild(img);
      qrEl.appendChild(hint);
    }
    if (card.dataset.paid === '1') return;
    const url = card.dataset.statusUrl;
    const statusEl = card.querySelector('.pey-codi-status');
    const timer = setInterval(function () {
      fetch(url)
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) {
          if (d && d.isPaid) {
            if (statusEl) statusEl.textContent = 'Pago CoDi confirmado. Cargando Ticket Digital...';
            clearInterval(timer);
            window.location.reload();
          }
        })
        .catch(function () {});
    }, 3000);
  });
})();
