/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        carbon: {
          950: "#090a0d",
          900: "#0f1116",
          850: "#14171f",
          800: "#1a1e28",
          700: "#252b38",
          600: "#343d4f",
        },
        crimson: {
          500: "#ef233c",
          600: "#d90429",
          700: "#a8071a",
        },
      },
      fontFamily: {
        sans: ["Inter", "Segoe UI", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "Cascadia Code", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
