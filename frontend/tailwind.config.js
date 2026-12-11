/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#F1F5F9',
          100: '#E2E8F0',
          600: '#244166',
          700: '#1B3352',
          800: '#14263F',
          900: '#0F223A',
        },
        teal: {
          50: '#EFF8F9',
          100: '#D6EEF0',
          500: '#2B8A93',
          600: '#1F6F78',
          700: '#185960',
        },
        lavender: {
          50: '#F5F3FB',
          100: '#EDE9F8',
          200: '#DCD5F2',
          500: '#7B6FA8',
          600: '#635790',
        },
        canvas: '#F7F8FA',
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
      boxShadow: {
        soft: '0 4px 20px -2px rgba(15, 34, 58, 0.06)',
        card: '0 1px 3px rgba(15, 34, 58, 0.05), 0 10px 24px -10px rgba(15, 34, 58, 0.06)',
      },
    },
  },
  plugins: [],
};
