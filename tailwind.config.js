/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./templates/**/*.html", "./static/js/*.js"],
  theme: {
    colors: {
      transparent: "transparent",
      current: "currentColor",
      paper: "#F1F3F2",
      shade: "#E3E8E6",
      rule: "#C5CDCA",
      ink: "#14191B",
      muted: "#525E5A",
      redstone: "#A91E0F",
    },
    fontFamily: {
      sans: ["Archivo", "Arial", "sans-serif"],
    },
  },
  plugins: [],
};
