/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          50: '#f0f0ff',
          100: '#e0e0ff',
          200: '#c7c7ff',
          300: '#a3a3ff',
          400: '#7a7aff',
          500: '#5c5cff',
          600: '#4b3fe3',
          700: '#3d35c7',
          800: '#322ea3',
          900: '#2d2b82',
        }
      }
    },
  },
  plugins: [
    require('@tailwindcss/typography'),
  ],
}
