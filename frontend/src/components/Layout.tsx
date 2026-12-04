import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { Menu, Ticket, X } from 'lucide-react'
import { useAuth } from '../auth/AuthProvider'

export function Layout() {
  const { user, logout, expired, clearExpired } = useAuth()
  const [menuOpen, setMenuOpen] = useState(false)
  const navigate = useNavigate()

  const closeMenu = () => setMenuOpen(false)
  const onLogout = () => {
    logout()
    closeMenu()
    navigate('/')
  }

  return (
    <div className="site-shell">
      {/* Skip to Main Content Link for Accessibility */}
      <a href="#main-content" className="skip-to-main">
        Skip to main content
      </a>
      
      <header className="site-header">
        <div className="header-inner">
          <Link to="/" className="brand" onClick={closeMenu} aria-label="TicketFlow home">
            <span className="brand-icon"><Ticket size={19} strokeWidth={2.2} /></span>
            <span>ticketflow<span className="brand-period">.</span></span>
          </Link>
          <button
            type="button"
            className="mobile-menu-toggle"
            aria-label={menuOpen ? 'Close navigation' : 'Open navigation'}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? <X size={21} /> : <Menu size={21} />}
          </button>
          <nav className={`main-nav ${menuOpen ? 'nav-open' : ''}`} aria-label="Main navigation">
            <NavLink to="/events" onClick={closeMenu}>Discover events</NavLink>
            {user ? (
              <>
                <NavLink to="/my-bookings" onClick={closeMenu}>My bookings</NavLink>
                <NavLink to="/my-tickets" onClick={closeMenu}>My tickets</NavLink>
                {(user.role === 'organizer' || user.role === 'admin') && (
                  <NavLink to="/organizer" onClick={closeMenu}>Organizer</NavLink>
                )}
                {user.role === 'admin' && (
                  <NavLink to="/admin" onClick={closeMenu}>Admin</NavLink>
                )}
                {user.role === 'staff' && (
                  <NavLink to="/staff/scanner" onClick={closeMenu}>Staff Scanner</NavLink>
                )}
                <NavLink to="/profile" onClick={closeMenu}>Profile</NavLink>
                <button className="nav-action" onClick={onLogout}>Sign out</button>
              </>
            ) : (
              <>
                <NavLink to="/login" onClick={closeMenu}>Sign in</NavLink>
                <Link to="/register" className="button button-primary nav-cta" onClick={closeMenu}>
                  Create account
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>
      {expired && (
        <div className="session-notice" role="status">
          Your session expired. Sign in again to continue.
          <button type="button" onClick={clearExpired} aria-label="Dismiss session notice">Dismiss</button>
        </div>
      )}
      <main className="main-content" id="main-content">
        <Outlet />
      </main>
      <footer className="site-footer">
        <div className="footer-inner">
          <Link to="/" className="footer-brand brand">
            <span className="brand-icon"><Ticket size={17} strokeWidth={2.2} /></span>
            <span>ticketflow<span className="brand-period">.</span></span>
          </Link>
          <p>&copy; {new Date().getFullYear()} TicketFlow. Fair tickets for real moments.</p>
          <nav className="footer-links" aria-label="Footer navigation">
            <Link to="/events">Discover</Link>
            <Link to="/login">Sign in</Link>
            {user && <Link to="/profile">Profile</Link>}
          </nav>
        </div>
      </footer>
    </div>
  )
}
