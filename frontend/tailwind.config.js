/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: "#F6F4EF",
        ink: "#0D0D0D",
        signal: "#FF5500",
        acid: "#DFFF4F",
      },
      fontFamily: {
        sans: ['"Space Grotesk"', "Inter", "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      boxShadow: {
        brutal: "4px 4px 0px 0px #0D0D0D",
        "brutal-sm": "2px 2px 0px 0px #0D0D0D",
        "brutal-orange": "4px 4px 0px 0px #FF5500",
      },
    },
  },
  plugins: [],
};
