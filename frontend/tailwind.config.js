export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#09111f",
        glow: "#8bf0cf",
        ember: "#ff9868",
      },
      boxShadow: {
        panel: "0 24px 80px rgba(15, 23, 42, 0.35)",
      },
    },
  },
  plugins: [],
};
