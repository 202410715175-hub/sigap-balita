/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{js,jsx}", "./components/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#14261f",
        leaf: {
          50: "#eef7f1",
          100: "#d6ebdd",
          200: "#aed7bd",
          300: "#7cbb95",
          400: "#4f9c70",
          500: "#2f7f55",
          600: "#226443",
          700: "#1c5037",
          800: "#183f2c",
          900: "#123024",
        },
        clay: {
          50: "#fdf4ee",
          100: "#fae4d4",
          200: "#f4c6a6",
          300: "#eba170",
          400: "#e07c42",
          500: "#cf6124",
          600: "#b44c1a",
          700: "#933c18",
          800: "#76321a",
          900: "#602b19",
        },
        danger: "#b42318",
        warn: "#b54708",
        ok: "#067647",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
