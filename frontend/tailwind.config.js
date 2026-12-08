/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      colors: {
        navy: {
          950: "#090d16",
          900: "#0e1525",
          850: "#131c31",
          800: "#19243d",
          700: "#243252",
        },
      },
    },
  },
  plugins: [],
};
