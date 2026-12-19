/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./templates/**/*.html", "./static/js/*.js"],
  theme: {
    colors: {
      gold: "#F5C542", // 1st
      silver: "#CBD5DC", // 2nd
      bronze: "#D08B4C", // 3rd
      quiet: "#7F8E9B", // everyone after that
      transparent: "transparent",
      current: "currentColor",
      night: "#141A21", // page
      shade: "#1C242D", // hovered rows
      lead: "#2A3744", // leader row, selected stat
      rule: "#2C3741", // hairlines
      line: "#667786", // heavy rules, field borders, link underlines
      bar: "#8298AA",
      muted: "#9AA8B3",
      moon: "#DAE1E5", // text
      redstone: "#F07F68",
    },
    fontFamily: {
      sans: ["Archivo", "Arial", "sans-serif"],
    },
  },
  plugins: [],
};
