/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        midnight: {
          950: '#03060D',
          900: '#080B14',
          800: '#0D1117',
          700: '#131920',
          600: '#1E2D40',
          500: '#2A3B57',
        },
        cyan: {
          DEFAULT: '#00D4FF',
          glow: 'rgba(0, 212, 255, 0.15)',
        },
        violet: {
          DEFAULT: '#8B5CF6',
          glow: 'rgba(139, 92, 246, 0.15)',
        },
        graphite: {
          900: '#1A1F2E',
          800: '#252B3D',
          700: '#333C52',
        },
        slate: {
          200: '#94A3B8',
          300: '#CBD5E1',
        },
      },
      fontFamily: {
        display: ['var(--font-space-grotesk)', 'sans-serif'],
        body: ['var(--font-ibm-plex-sans)', 'sans-serif'],
        mono: ['var(--font-jetbrains-mono)', 'monospace'],
      },
      boxShadow: {
        glow: '0 0 20px rgba(0, 212, 255, 0.15)',
        'glow-violet': '0 0 20px rgba(139, 92, 246, 0.15)',
        'glow-strong': '0 0 40px rgba(0, 212, 255, 0.25)',
      },
      keyframes: {
        'scan-down': {
          '0%': { transform: 'translateY(-110%)' },
          '100%': { transform: 'translateY(110%)' },
        },
        'dash-flow': {
          to: { strokeDashoffset: '-320' },
        },
      },
      animation: {
        scan: 'scan-down 7s linear infinite',
        dash: 'dash-flow 6s linear infinite',
      },
      backgroundImage: {
        'gradient-radial': 'radial-gradient(var(--tw-gradient-stops))',
        'hero-glow': 'radial-gradient(ellipse 80% 50% at 50% -20%, rgba(0, 212, 255, 0.15), transparent)',
      },
    },
  },
  plugins: [],
};
