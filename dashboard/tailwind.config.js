/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        k8: {
          dark: "#12102A",
          card: "#1C1938",
          surface: "#252246",
          border: "#3A3660",
          borderLight: "#4A4580",
          purple: "#8B7EC8",
          purpleLight: "#A99FD8",
          pink: "#E0607A",
          coral: "#E87055",
          white: "#F0EEFF",
          muted: "#7A75A0",
          mutedLight: "#9D98C0",
          green: "#5CC8A0",
          amber: "#E8B455",
        },
      },
      fontFamily: { sans: ["'DM Sans'", "system-ui", "sans-serif"] },
    },
  },
  plugins: [],
};
