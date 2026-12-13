/** Preset de Tailwind con los tokens de Tequio. Uso: presets: [require("@tequio/shared/tailwind.preset.cjs")] */
module.exports = {
  theme: {
    extend: {
      colors: {
        papel: "#FAF7F2",
        superficie: "#FFFFFF",
        borde: "#E7E1D8",
        carbon: "#1C1C1E",
        gris: "#4B5563",
        nopal: { DEFAULT: "#1F6B45", suave: "#E3F1E8" },
        rosa: "#C2185B",
        maiz: "#F2B705",
        ambar: { texto: "#92400E", fondo: "#FEF3C7" },
        error: "#B42318",
      },
      fontFamily: {
        sans: ['"Atkinson Hyperlegible"', "system-ui", "-apple-system", '"Segoe UI"', "Roboto", "sans-serif"],
      },
      borderRadius: { sm: "8px", md: "12px", lg: "16px" },
      boxShadow: { card: "0 1px 2px rgba(28,28,30,.06), 0 1px 1px rgba(28,28,30,.04)" },
      minHeight: { tap: "44px" },
      minWidth: { tap: "44px" },
      fontSize: { money: ["64px", { lineHeight: "1.1" }] },
    },
  },
};
