// Tokens de diseño ligeros (docs/research/08 §4). Mismo valor que tokens.css y tailwind.preset.cjs.
// Contraste WCAG calculado sobre `papel`, salvo donde se indica.
export const colors = {
  papel: "#FAF7F2", // fondo
  superficie: "#FFFFFF", // tarjetas
  borde: "#E7E1D8",
  carbon: "#1C1C1E", // texto principal 15.92:1
  gris: "#4B5563", // texto secundario 7.07:1
  nopal: "#1F6B45", // primario / pagado, blanco encima 6.47:1
  nopalSuave: "#E3F1E8",
  rosa: "#C2185B", // acento / foco 5.50:1
  maiz: "#F2B705", // destacados, solo con texto carbon 9.36:1
  ambarTexto: "#92400E", // SIMULADO sobre ambarFondo 6.37:1
  ambarFondo: "#FEF3C7",
  error: "#B42318",
} as const;

export const space = { 0: "0", 1: "4px", 2: "8px", 3: "12px", 4: "16px", 5: "20px", 6: "24px", 8: "32px", 10: "40px", 12: "48px", 16: "64px" } as const;

export const radius = { sm: "8px", md: "12px", lg: "16px", pill: "999px" } as const;

export const font = {
  // Sin descargas: pila de sistema. Atkinson Hyperlegible es opcional (font-display: swap).
  sans: '"Atkinson Hyperlegible", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
  numeric: "tabular-nums",
  size: { xs: "14px", sm: "16px", md: "18px", lg: "22px", xl: "28px", "2xl": "36px", "3xl": "48px", money: "64px" },
  lineHeight: 1.5,
} as const;

export const shadow = { card: "0 1px 2px rgba(28,28,30,.06), 0 1px 1px rgba(28,28,30,.04)" } as const;

export const motion = { fast: "120ms", base: "180ms", easing: "cubic-bezier(.2,.8,.2,1)" } as const;

export const breakpoints = { mobile: 360, tablet: 768, desktop: 1280 } as const;

export const tapTargetMin = "44px";
