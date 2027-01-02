/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        naval: {
          bg: "#050c17",
          deep: "#040911",
          panel: "#0a1628",
          panelAlt: "#0d1c33",
          border: "#1a3352",
          borderBright: "#254a75",
          cyan: "#38bdf8",
          green: "#00e5a0",
          emerald: "#10b981",
          amber: "#f59e0b",
          coral: "#fb923c",
          red: "#ef4444",
          text: "#e6eef8",
          muted: "#7c97b8",
        },
      },
      fontFamily: {
        mono: ['"Consolas"', '"JetBrains Mono"', '"Courier New"', "ui-monospace", "monospace"],
        sans: ['"Segoe UI"', "system-ui", "-apple-system", "sans-serif"],
      },
      boxShadow: {
        panel: "0 4px 20px rgba(0, 0, 0, 0.35)",
        glowGreen: "0 0 16px rgba(0, 229, 160, 0.28)",
        glowAmber: "0 0 16px rgba(245, 158, 11, 0.28)",
        glowRed: "0 0 20px rgba(239, 68, 68, 0.42)",
        glowCyan: "0 0 16px rgba(56, 189, 248, 0.24)",
      },
      keyframes: {
        alertPulse: {
          "0%, 100%": {
            borderColor: "#ef4444",
            boxShadow: "0 0 10px rgba(239, 68, 68, 0.32)",
          },
          "50%": {
            borderColor: "#fca5a5",
            boxShadow: "0 0 24px rgba(239, 68, 68, 0.72)",
          },
        },
      },
      animation: {
        alertPulse: "alertPulse 1.2s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
