/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Jira-status accent colors, used across the board columns.
        status: {
          open: "#0b5cad",
          progress: "#b45309",
          done: "#15803d",
        },
      },
    },
  },
  plugins: [],
};
