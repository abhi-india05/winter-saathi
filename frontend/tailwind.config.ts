import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        winter: {
          cream: '#FAF7F2',
          surface: '#FFFFFF',
          mist: '#EEF3F7',
          navy: '#14263C',
          slate: '#334E68',
          teal: '#1D6F7A',
          sky: '#3A7CA5',
          amber: '#C97A16',
          crimson: '#B91C1C',
          sage: '#1E7A56',
        },
      },
      fontFamily: {
        sans: ['Inter', 'Noto Sans Devanagari', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};

export default config;
