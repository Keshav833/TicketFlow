// Design tokens for TicketFlow
// Single source of truth for colors, spacing, typography, etc.

export const tokens = {
  colors: {
    // Primary
    ink: '#17233d',           // Primary text
    muted: '#64708a',         // Secondary text
    mutedLight: '#8e98ab',    // Tertiary text
    accent: '#4f46e5',        // Primary brand
    accentDark: '#4338ca',    // Primary brand hover
    
    // Surfaces
    surface: '#ffffff',       // Cards, panels
    canvas: '#f7f8fc',        // Page background
    line: '#e6e9f1',          // Borders, dividers
    
    // Status
    success: '#247449',
    successBg: '#e5f7ed',
    warning: '#8b641e',
    warningBg: '#fff5dc',
    error: '#93544d',
    errorBg: '#fff0ed',
    info: '#6552a4',
    infoBg: '#f0ecff',
    
    // Semantic
    held: '#6552a4',
    heldBg: '#f0ecff',
    confirmed: '#247449',
    confirmedBg: '#e5f7ed',
    pending: '#8b641e',
    pendingBg: '#fff5dc',
    expired: '#93544d',
    expiredBg: '#fff0ed',
  },
  
  spacing: {
    xs: '0.25rem',    // 4px
    sm: '0.5rem',     // 8px
    md: '1rem',       // 16px
    lg: '1.5rem',     // 24px
    xl: '2rem',       // 32px
    '2xl': '3rem',    // 48px
    '3xl': '4rem',    // 64px
  },
  
  fontSize: {
    xs: '0.75rem',    // 12px
    sm: '0.875rem',   // 14px
    base: '1rem',     // 16px
    lg: '1.125rem',   // 18px
    xl: '1.25rem',    // 20px
    '2xl': '1.5rem',  // 24px
    '3xl': '2rem',    // 32px
    '4xl': '2.5rem',  // 40px
  },
  
  radius: {
    sm: '0.5rem',     // 8px
    md: '0.75rem',    // 12px
    lg: '1rem',       // 16px
    xl: '1.125rem',   // 18px
    card: '1.125rem', // 18px
  },
  
  shadow: {
    sm: '0 1px 2px 0 rgb(0 0 0 / 0.05)',
    md: '0 4px 6px -1px rgb(0 0 0 / 0.1)',
    lg: '0 10px 15px -3px rgb(0 0 0 / 0.1)',
    card: '0 12px 32px rgba(25, 38, 68, 0.06)',
  },
  
  transition: {
    fast: '150ms',
    base: '200ms',
    slow: '300ms',
  },
} as const

export type Tokens = typeof tokens
