/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Inter"', "system-ui", "sans-serif"],
      },
      colors: {
        ink: {
          50: "#f5f7fb",
          100: "#e7ebf3",
          200: "#c7cfdf",
          300: "#9ba6bf",
          400: "#6b7794",
          500: "#475070",
          600: "#2f3553",
          700: "#1f2540",
          800: "#141831",
          900: "#0a0d20",
          950: "#05071a",
        },
        accent: {
          400: "#7c8cff",
          500: "#5b6dff",
          600: "#3d4ff0",
        },
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(124,140,255,0.25), 0 12px 48px -12px rgba(91,109,255,0.45)",
        soft: "0 1px 2px rgba(15,23,42,0.04), 0 8px 32px -8px rgba(15,23,42,0.12)",
      },
      keyframes: {
        shimmer: {
          "0%": { backgroundPosition: "-400px 0" },
          "100%": { backgroundPosition: "400px 0" },
        },
        floatY: {
          "0%, 100%": { transform: "translateY(0)" },
          "50%": { transform: "translateY(-6px)" },
        },
        gradientPan: {
          "0%, 100%": { backgroundPosition: "0% 50%" },
          "50%": { backgroundPosition: "100% 50%" },
        },
        caret: {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0" },
        },
      },
      animation: {
        shimmer: "shimmer 1.6s linear infinite",
        floatY: "floatY 6s ease-in-out infinite",
        gradientPan: "gradientPan 12s ease infinite",
        caret: "caret 1s steps(2) infinite",
      },
    },
  },
  plugins: [],
};
