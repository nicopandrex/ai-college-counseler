import type { Config } from "tailwindcss";

/** Notebook sketch: cream paper, pen ink, muted highlighters. */
const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: "#FBF7EC",
        desk: "#EFE6D2",
        ink: "#27304A", // ballpoint blue-black
        pencil: "#6E6A75",
        ruled: "#CFDDEB",
        margin: "#EE9A95",
        hl: {
          yellow: "#FBE58A",
          green: "#C3E0A6",
          blue: "#AFD3EE",
          orange: "#F7C994",
          mint: "#B3DFD3",
          slate: "#CDD6E0",
          tan: "#E5D7AE",
        },
        pen: { red: "#D9453B", blue: "#2C5BB8" },
      },
      fontFamily: {
        sans: ["var(--font-hand)", "Comic Sans MS", "cursive"],
        marker: ["var(--font-marker)", "var(--font-hand)", "cursive"],
      },
      keyframes: {
        wiggle: { "0%, 100%": { transform: "rotate(-6deg)" }, "50%": { transform: "rotate(6deg)" } },
        rise: { from: { opacity: "0", transform: "translateY(6px)" }, to: { opacity: "1", transform: "none" } },
        bob: { "0%, 80%, 100%": { transform: "translateY(0)", opacity: "0.35" }, "40%": { transform: "translateY(-5px)", opacity: "1" } },
        shimmer: { from: { backgroundPosition: "0 0" }, to: { backgroundPosition: "28px 0" } },
      },
      animation: {
        wiggle: "wiggle 0.6s ease-in-out infinite",
        rise: "rise 0.25s ease-out both",
        bob: "bob 1.2s ease-in-out infinite",
        shimmer: "shimmer 0.8s linear infinite",
      },
    },
  },
  plugins: [],
};
export default config;
