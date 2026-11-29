/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx,vue}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"IBM Plex Sans"', '"IBM Plex Sans Arabic"', "sans-serif"],
        ar:   ['"IBM Plex Sans Arabic"', '"IBM Plex Sans"', "sans-serif"],
      },
      fontSize: {
        "large-title": ["2.125rem", "3rem"],
        "title-1":     ["1.75rem", "2.5rem"],
        "title-2":     ["1.375rem", "2rem"],
        "title-3":     ["1.25rem", "2rem"],
        body:          ["1rem", "1.5rem"],
        callout:       ["0.9375rem", "1.5rem"],
        footnote:      ["0.875rem", "1.5rem"],
        "caption-1":   ["0.75rem", "1rem"],
        "caption-2":   ["0.625rem", "1rem"],
      },
      colors: {
        primary:   { 100: "#E1D6FF", 200: "#A38EDE", 300: "#7457C5", 400: "#440099", 500: "#230575", DEFAULT: "#440099", tint: "#EDE9F8" },
        secondary: { 100: "#CCE2FF", 200: "#78C4DD", 300: "#1877F2", 400: "#004FB5", 500: "#002C66", tint: "#F0F9FB" },
        gray: {
          100: "#F2F2F7", 200: "#E5E5EA", 300: "#D1D1D6", 400: "#C7C7CC", 500: "#AEAEB2",
          600: "#8E8E93", 700: "#636366", 800: "#48484A", 900: "#3A3A3C", 1000: "#1C1C1E",
        },
        ink:      { DEFAULT: "#2E2D2C", muted: "#808080" },
        surface:  { DEFAULT: "#FFFFFF", subtle: "#F2F2F2" },
        positive: { 400: "#E6FFEC", 500: "#248A3D", 600: "#1E7734" },
        negative: { 400: "#FFE5E8", 500: "#D70015", 600: "#BB0011" },
        warning:  { 400: "#FFF2E5", 500: "#FF800A", 600: "#DE6E07" },
        alert:    { 400: "#FFFBE5", 500: "#FFD60A", 600: "#E5BF00" },
      },
      borderRadius: {
        DEFAULT: "8px",
        card: "10px",
        panel: "20px",
        section: "35px",
      },
      boxShadow: {
        sm: "0 1px 0 0 #D1D1D6",
        md: "-1px 1px 4px 0 #170D4742",
        lg: "0 4px 20px 0 #26262626, 2px 0 3px 0 #2626261A",
        dropdown: "3px 3px 10px 0 rgba(0,0,0,.16)",
      },
      maxWidth: { container: "1140px" },
      spacing: { sidebar: "296px" },
      screens: { nav: "1286px" },
    },
  },
  plugins: [],
};
