import { useEffect, useState } from 'react'
import {
  AlertCircle,
  Briefcase,
  CheckCircle2,
  Clock,
  ExternalLink,
  LogOut,
  Mail,
  Shield,
  UserCheck,
  UserRound,
} from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { getApiErrorMessage } from '../api/client'
import { useAuth } from '../auth/AuthProvider'
import type { OrganizerApplication } from '../types'

export function ProfilePage() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const [application, setApplication] = useState<OrganizerApplication | null>(null)
  const [loadingApp, setLoadingApp] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [successMsg, setSuccessMsg] = useState('')
  const [showForm, setShowForm] = useState(false)

  const [formData, setFormData] = useState({
    organization_name: '',
    phone: '',
    description: '',
  })

  useEffect(() => {
    if (user?.role === 'customer' || !user?.role) {
      setLoadingApp(true)
      api
        .getOrganizerApplication()
        .then(({ data }) => {
          setApplication(data)
        })
        .catch(() => {
          // If checking application fails or user has none, silently ignore
        })
        .finally(() => setLoadingApp(false))
    } else {
      setLoadingApp(false)
    }
  }, [user])

  const signOut = () => {
    logout()
    navigate('/')
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setSuccessMsg('')

    if (!formData.organization_name.trim()) {
      setError('Please provide an organization name.')
      return
    }

    try {
      setSubmitting(true)
      const { data } = await api.applyOrganizer(formData)
      setApplication(data)
      setShowForm(false)
      setSuccessMsg('Your application has been submitted successfully!')
    } catch (cause) {
      setError(getApiErrorMessage(cause))
    } finally {
      setSubmitting(false)
    }
  }

  if (!user) return null

  const roleLabels: Record<string, string> = {
    admin: 'Administrator',
    organizer: 'Event Organizer',
    staff: 'Gate Staff',
    customer: 'Customer',
  }

  const roleDisplay = roleLabels[user.role || 'customer'] || 'Customer'

  return (
    <div className="content-wrap page-section narrow-page">
      <div className="page-heading">
        <p className="eyebrow">YOUR ACCOUNT</p>
        <h1>Profile</h1>
        <p>Your TicketFlow account details and permissions.</p>
      </div>

      <section className="profile-card">
        <span className="profile-avatar"><UserRound size={27} /></span>
        <div className="profile-row">
          <span>Username</span>
          <strong>{user.username}</strong>
        </div>
        <div className="profile-row">
          <span><Mail size={15} /> Email address</span>
          <strong>{user.email || 'Not provided'}</strong>
        </div>
        <div className="profile-row">
          <span><Shield size={15} /> Account role</span>
          <strong>
            <span className={`status-pill ${user.role === 'admin' ? 'status-confirmed' : user.role === 'organizer' ? 'status-confirmed' : 'status-held'}`}>
              {roleDisplay}
            </span>
          </strong>
        </div>
        <p className="ticket-note">Profile editing is not supported by the current account API.</p>
        <button className="button button-secondary" onClick={signOut}>
          <LogOut size={16} /> Sign out
        </button>
      </section>

      {/* Role specific actions */}
      {user.role === 'organizer' && (
        <section className="profile-card" style={{ marginTop: '24px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '10px' }}>
            <Briefcase size={20} color="var(--accent, #4f46e5)" />
            <h2 style={{ fontSize: '1.1rem', margin: 0 }}>Organizer Access Active</h2>
          </div>
          <p style={{ color: 'var(--muted, #64748b)', fontSize: '0.88rem', margin: '0 0 16px 0' }}>
            You are a verified event organizer. You can manage your venues, schedule events, and view attendee analytics.
          </p>
          <Link to="/organizer" className="button button-primary">
            Open Organizer Dashboard <ExternalLink size={16} />
          </Link>
        </section>
      )}

      {user.role === 'admin' && (
        <section className="profile-card" style={{ marginTop: '24px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '10px' }}>
            <Shield size={20} color="var(--accent, #4f46e5)" />
            <h2 style={{ fontSize: '1.1rem', margin: 0 }}>Admin Privileges</h2>
          </div>
          <p style={{ color: 'var(--muted, #64748b)', fontSize: '0.88rem', margin: '0 0 16px 0' }}>
            You have full system administrator privileges across users, payments, refunds, and organizer applications.
          </p>
          <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
            <Link to="/admin" className="button button-primary">
              Admin Dashboard <ExternalLink size={16} />
            </Link>
            <Link to="/organizer" className="button button-secondary">
              Organizer Dashboard
            </Link>
          </div>
        </section>
      )}

      {user.role === 'staff' && (
        <section className="profile-card" style={{ marginTop: '24px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '10px' }}>
            <UserCheck size={20} color="var(--accent, #4f46e5)" />
            <h2 style={{ fontSize: '1.1rem', margin: 0 }}>Gate Staff Access</h2>
          </div>
          <p style={{ color: 'var(--muted, #64748b)', fontSize: '0.88rem', margin: '0 0 16px 0' }}>
            You are authorized to validate QR tickets at event entrance gates.
          </p>
          <Link to="/staff/scanner" className="button button-primary">
            Launch Ticket Scanner <ExternalLink size={16} />
          </Link>
        </section>
      )}

      {/* Customer Organizer Application Section */}
      {(user.role === 'customer' || !user.role) && (
        <section className="profile-card" style={{ marginTop: '24px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '12px' }}>
            <Briefcase size={20} color="var(--accent, #4f46e5)" />
            <h2 style={{ fontSize: '1.15rem', margin: 0 }}>Event Organizer Application</h2>
          </div>

          {loadingApp ? (
            <p style={{ color: 'var(--muted)', fontSize: '0.88rem' }}>Checking application status…</p>
          ) : application ? (
            <div style={{ marginTop: '8px' }}>
              {application.status === 'pending' && (
                <div style={{ background: '#fef3c7', border: '1px solid #fde68a', borderRadius: '10px', padding: '16px', color: '#92400e' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontWeight: 600, marginBottom: '6px' }}>
                    <Clock size={18} />
                    <span>Application Under Review</span>
                  </div>
                  <p style={{ margin: '0 0 12px 0', fontSize: '0.88rem' }}>
                    Your application to become an event organizer for <strong>{application.organization_name}</strong> was received on {new Date(application.created_at).toLocaleDateString()}. Platform administrators will review your credentials shortly.
                  </p>
                  <div style={{ fontSize: '0.82rem', borderTop: '1px solid #fde68a', paddingTop: '8px' }}>
                    <div><strong>Phone:</strong> {application.phone || 'Not provided'}</div>
                    {application.description && <div style={{ marginTop: '4px' }}><strong>Bio:</strong> {application.description}</div>}
                  </div>
                </div>
              )}

              {application.status === 'approved' && (
                <div style={{ background: '#ecfdf5', border: '1px solid #a7f3d0', borderRadius: '10px', padding: '16px', color: '#065f46' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontWeight: 600, marginBottom: '6px' }}>
                    <CheckCircle2 size={18} />
                    <span>Application Approved!</span>
                  </div>
                  <p style={{ margin: '0 0 12px 0', fontSize: '0.88rem' }}>
                    Congratulations! Your application for <strong>{application.organization_name}</strong> was approved. You now have full organizer privileges.
                  </p>
                  <Link to="/organizer" className="button button-primary">
                    Go to Organizer Dashboard <ExternalLink size={16} />
                  </Link>
                </div>
              )}

              {application.status === 'rejected' && (
                <div style={{ background: '#fef2f2', border: '1px solid #fecaca', borderRadius: '10px', padding: '16px', color: '#991b1b' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontWeight: 600, marginBottom: '6px' }}>
                    <AlertCircle size={18} />
                    <span>Application Not Approved</span>
                  </div>
                  <p style={{ margin: '0 0 8px 0', fontSize: '0.88rem' }}>
                    Your application for <strong>{application.organization_name}</strong> was not approved.
                  </p>
                  {application.review_note && (
                    <p style={{ margin: '0 0 12px 0', fontSize: '0.84rem', fontStyle: 'italic', background: 'white', padding: '8px', borderRadius: '6px', border: '1px solid #fecaca' }}>
                      Reason: {application.review_note}
                    </p>
                  )}
                  {!showForm ? (
                    <button
                      type="button"
                      className="button button-secondary"
                      onClick={() => setShowForm(true)}
                    >
                      Submit a new application
                    </button>
                  ) : null}
                </div>
              )}
            </div>
          ) : null}

          {/* Application Form for new applicants or re-application */}
          {(!application || (application.status === 'rejected' && showForm)) && !loadingApp && (
            <div style={{ marginTop: '12px' }}>
              <p style={{ color: 'var(--muted, #64748b)', fontSize: '0.88rem', margin: '0 0 16px 0' }}>
                Want to list and sell tickets for your own events on TicketFlow? Submit an organizer application below to request organizer permissions.
              </p>

              {error && (
                <div style={{ background: '#fef2f2', border: '1px solid #fecaca', padding: '10px 14px', borderRadius: '8px', color: '#b91c1c', fontSize: '0.85rem', marginBottom: '14px' }}>
                  {error}
                </div>
              )}

              {successMsg && (
                <div style={{ background: '#ecfdf5', border: '1px solid #a7f3d0', padding: '10px 14px', borderRadius: '8px', color: '#065f46', fontSize: '0.85rem', marginBottom: '14px' }}>
                  {successMsg}
                </div>
              )}

              <form onSubmit={handleSubmit} style={{ display: 'grid', gap: '14px' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '0.84rem', fontWeight: 600, marginBottom: '4px' }}>
                    Organization / Company Name *
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Acme Productions or City Arts Festival"
                    value={formData.organization_name}
                    onChange={(e) => setFormData({ ...formData, organization_name: e.target.value })}
                    style={{ width: '100%', padding: '10px 12px', border: '1px solid var(--line, #cbd5e1)', borderRadius: '8px', fontSize: '0.9rem' }}
                  />
                </div>

                <div>
                  <label style={{ display: 'block', fontSize: '0.84rem', fontWeight: 600, marginBottom: '4px' }}>
                    Contact Phone Number
                  </label>
                  <input
                    type="tel"
                    placeholder="e.g. +91 98765 43210"
                    value={formData.phone}
                    onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                    style={{ width: '100%', padding: '10px 12px', border: '1px solid var(--line, #cbd5e1)', borderRadius: '8px', fontSize: '0.9rem' }}
                  />
                </div>

                <div>
                  <label style={{ display: 'block', fontSize: '0.84rem', fontWeight: 600, marginBottom: '4px' }}>
                    Description & Planned Events
                  </label>
                  <textarea
                    rows={3}
                    placeholder="Tell us about the events you organize, typical venue capacities, and past experience."
                    value={formData.description}
                    onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                    style={{ width: '100%', padding: '10px 12px', border: '1px solid var(--line, #cbd5e1)', borderRadius: '8px', fontSize: '0.9rem', resize: 'vertical' }}
                  />
                </div>

                <div style={{ display: 'flex', gap: '10px', alignItems: 'center', marginTop: '6px' }}>
                  <button
                    type="submit"
                    className="button button-primary"
                    disabled={submitting}
                  >
                    {submitting ? 'Submitting…' : 'Submit Application'}
                  </button>
                  {showForm && (
                    <button
                      type="button"
                      className="button button-secondary"
                      onClick={() => setShowForm(false)}
                    >
                      Cancel
                    </button>
                  )}
                </div>
              </form>
            </div>
          )}
        </section>
      )}
    </div>
  )
}
