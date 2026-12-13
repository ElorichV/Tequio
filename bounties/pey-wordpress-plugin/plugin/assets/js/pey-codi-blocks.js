(function () {
  if (!window.wc || !window.wc.wcBlocksRegistry) return;
  const settings = window.wc.wcSettings.getSetting('pey_codi_data', {});
  const el = window.wp.element.createElement;
  const decode = window.wp.htmlEntities.decodeEntities;
  const label = decode(settings.title || 'Pagar con CoDi (Sin comisiones)');

  window.wc.wcBlocksRegistry.registerPaymentMethod({
    name: 'pey_codi',
    label: el('span', null, label),
    content: el('p', null, decode(settings.description || 'Pago bancario instantaneo con CoDi.')),
    edit: el('p', null, decode(settings.description || 'Pago bancario instantaneo con CoDi.')),
    canMakePayment: function () { return true; },
    ariaLabel: label,
    supports: { features: (settings.supports || ['products']) }
  });
})();
