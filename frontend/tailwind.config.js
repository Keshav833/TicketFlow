import { tokens } from './src/design-tokens'

/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        ink: tokens.colors.ink,
        muted: tokens.colors.muted,
        'muted-light': tokens.colors.mutedLight,
        accent: tokens.colors.accent,
        'accent-dark': tokens.colors.accentDark,
        surface: tokens.colors.surface,
        canvas: tokens.colors.canvas,
        line: tokens.colors.line,
        
        // Status colors
        success: tokens.colors.success,
        'success-bg': tokens.colors.successBg,
        warning: tokens.colors.warning,
        'warning-bg': tokens.colors.warningBg,
        error: tokens.colors.error,
        'error-bg': tokens.colors.errorBg,
        info: tokens.colors.info,
        'info-bg': tokens.colors.infoBg,
      },
      spacing: tokens.spacing,
      fontSize: tokens.fontSize,
      borderRadius: tokens.radius,
      boxShadow: tokens.shadow,
      transitionDuration: tokens.transition,
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
