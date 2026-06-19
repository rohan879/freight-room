import type { Config } from "tailwindcss";

// Design tokens from .docs/design/Freight Room.dc.html (v2 visual system).
const config: Config = {
  content: [
    "./pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        // surfaces
        void: "#090d13",
        surface: "#10161f",
        raised: "#18212d",
        console: "#0b1016",
        topbar: "#0d131b",
        panel: "#0a0f16",
        // accents
        live: "#3fdca0",
        action: "#5b8def",
        warn: "#f2b441",
        alert: "#f0635f",
        // hairlines / borders
        line: "#1f2a37",
        "line-2": "#1c2735",
        "line-3": "#20303f",
        "line-4": "#1a2533",
        hair: "#161f2b",
        // text
        ink: "#eef2f7",
        "ink-2": "#cdd7e2",
        "ink-3": "#a9b6c6",
        mute: "#8b9aac",
        "mute-2": "#7c8a9c",
        faint: "#5f6e80",
        "faint-2": "#4f6076",
      },
      fontFamily: {
        sans: ["var(--font-hanken)", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["var(--font-jetbrains)", "ui-monospace", "monospace"],
      },
      letterSpacing: {
        label: "0.18em",
        kicker: "0.28em",
      },
      keyframes: {
        "fr-pulse": {
          "0%": { transform: "scale(1)", opacity: "0.55" },
          "70%": { transform: "scale(2.6)", opacity: "0" },
          "100%": { opacity: "0" },
        },
        "fr-blink": {
          "0%,100%": { opacity: "1" },
          "50%": { opacity: "0.35" },
        },
        "fr-dash": { to: { "stroke-dashoffset": "-32" } },
        "fr-rise": {
          "0%": { opacity: "0", transform: "translateY(6px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        "fr-pulse": "fr-pulse 2s infinite",
        "fr-blink": "fr-blink 1.6s infinite",
        "fr-dash": "fr-dash 1.5s linear infinite",
        "fr-rise": "fr-rise 0.4s ease-out both",
      },
      backgroundImage: {
        "gradient-radial": "radial-gradient(var(--tw-gradient-stops))",
      },
    },
  },
  plugins: [],
};
export default config;
