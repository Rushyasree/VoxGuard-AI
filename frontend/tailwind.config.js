/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#F7F6F2',
        surface: '#FFFFFF',
        'surface-subtle': '#F2F0EA',
        forest: {
          950: '#0F1E16',
          900: '#15291E',
          800: '#1E382A',
          700: '#2A4A38',
        },
        sage: {
          50: '#F2F6F3',
          100: '#E1EAE3',
          200: '#C4D6C8',
          500: '#5C7C68',
          600: '#496654',
          700: '#395142',
        },
        ink: {
          900: '#181C19',
          700: '#373D38',
          500: '#646B65',
          400: '#8A918B',
        },
        border: {
          DEFAULT: '#E5E3DC',
          strong: '#D4D1C8',
        },
      },
      fontFamily: {
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      boxShadow: {
        card: '0 1px 2px 0 rgba(20, 30, 22, 0.04)',
      },
    },
  },
  plugins: [],
}
