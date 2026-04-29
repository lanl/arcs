// tailwind.config.js
/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        'nord-bg': '#2E3440',      // The main background color
        'nord-panel': '#3B4252',   // For cards and panels
        'nord-border': '#4C566A',  // Borders and dividers
        'nord-frost': '#E5E9F0',   // Primary text color
        'nord-snow': '#D8DEE9',    // Secondary text color
        'nord-aurora-red': '#BF616A', // A vibrant accent for errors or attention
        'nord-aurora-blue': '#81A1C1', // The main accent color for buttons and links
      },
      fontFamily: {
        sans: ['Inter', 'sans-serif'],
        heading: ['Poppins', 'sans-serif'],
      },
      boxShadow: {
        'nord': '0 4px 14px 0 rgba(0, 0, 0, 0.25)', // A softer, more modern shadow
      }
    },
  },
  plugins: [],
}