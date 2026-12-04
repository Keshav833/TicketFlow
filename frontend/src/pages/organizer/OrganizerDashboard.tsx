import { useEffect, useState } from 'react'
import { useAuth } from '../../auth/AuthProvider'
import { LoadingState, ErrorState } from '../../components/Feedback'
import { Plus, TrendingUp, Ticket, AlertCircle, Users, DollarSign, BarChart3, Calendar } from 'lucide-react'
import type { OrganizerDashboardStats, OrganizerEvent } from '../../types/dashboards'
import OrganizerEventList from '../../components/dashboards/OrganizerEventList'
import OrganizerEventForm from '../../components/dashboards/OrganizerEventForm'
import { api } from '../../api'

type TabType = 'overview' | 'events' | 'create'

export default function OrganizerDashboard() {
  const { user } = useAuth()
  const [activeTab, setActiveTab] = useState<TabType>('overview')
  const [stats, setStats] = useState<OrganizerDashboardStats | null>(null)
  const [events, setEvents] = useState<OrganizerEvent[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (user?.role !== 'organizer' && user?.role !== 'admin') {
      setError('You do not have permission to access the organizer dashboard')
      setLoading(false)
      return
    }

    Promise.all([fetchStats(), fetchEvents()]).finally(() => setLoading(false))
  }, [user])

  const fetchStats = async () => {
    try {
      const { data } = await api.organizerStats()
      setStats(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load stats')
    }
  }

  const fetchEvents = async () => {
    try {
      const { data } = await api.organizerEvents()
      setEvents((data as any).results || data)
    } catch (err) {
      // Silently fail for events
    }
  }

  if (!user || (user.role !== 'organizer' && user.role !== 'admin')) {
    return (
      <div className="content-wrap page-section">
        <ErrorState
          title="Access Denied"
          message="You must be an event organizer to access this dashboard"
        />
      </div>
    )
  }

  return (
    <main className="dashboard-layout">
      <div className="content-wrap">
        {/* Header */}
        <div className="dashboard-header">
          <div>
            <p className="eyebrow">ORGANIZER PORTAL</p>
            <h1>Your Dashboard</h1>
            <p className="dashboard-subtitle">Manage your events and track performance</p>
          </div>
        </div>

        {/* Tabs */}
        <div className="dashboard-tabs">
          {(
            [
              { id: 'overview' as TabType, label: 'Overview', icon: TrendingUp },
              { id: 'events' as TabType, label: 'My Events', icon: Ticket },
              { id: 'create' as TabType, label: 'Create Event', icon: Plus },
            ] as const
          ).map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setActiveTab(id)}
              className={`dashboard-tab ${activeTab === id ? 'dashboard-tab-active' : ''}`}
            >
              <Icon size={18} />
              {label}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="dashboard-content">
          {error && <ErrorState title="Error" message={error} />}
          {loading && activeTab === 'overview' ? (
            <LoadingState label="Loading dashboard" />
          ) : (
            <>
              {activeTab === 'overview' && stats && <OverviewTab data={stats} />}
              {activeTab === 'events' && <OrganizerEventList events={events} onEventUpdate={fetchEvents} />}
              {activeTab === 'create' && <OrganizerEventForm onEventCreated={fetchEvents} />}
            </>
          )}
        </div>
      </div>
    </main>
  )
}

function OverviewTab({ data }: { data: OrganizerDashboardStats }) {
  const totalSeats = data.total_seats_available + data.total_seats_sold + data.total_seats_held
  const soldPercentage = totalSeats > 0 ? Math.round((data.total_seats_sold / totalSeats) * 100) : 0

  return (
    <div className="dashboard-overview">
      {/* Key Metrics Grid */}
      <div className="stats-grid">
        <StatCard 
          label="Total Events" 
          value={data.total_events} 
          icon={<Calendar size={22} />}
          color="purple"
        />
        <StatCard 
          label="Upcoming Events" 
          value={data.upcoming_events} 
          icon={<BarChart3 size={22} />}
          color="blue"
        />
        <StatCard 
          label="Total Revenue" 
          value={`$${data.total_revenue}`} 
          icon={<DollarSign size={22} />}
          color="green"
        />
        <StatCard 
          label="Tickets Sold" 
          value={data.total_tickets_sold} 
          icon={<Users size={22} />}
          color="orange"
        />
      </div>

      {/* Detailed Stats */}
      <div className="stats-detailed-grid">
        {/* Events Overview */}
        <div className="stat-detail-card">
          <div className="stat-detail-header">
            <Calendar size={20} />
            <h3>Events Overview</h3>
          </div>
          <div className="stat-detail-body">
            <StatRow label="Total Events" value={data.total_events} />
            <StatRow label="Upcoming" value={data.upcoming_events} highlight="accent" />
            <StatRow label="Past Events" value={data.past_events} />
            <StatRow label="Cancelled" value={data.cancelled_events} highlight="muted" />
          </div>
        </div>

        {/* Revenue & Bookings */}
        <div className="stat-detail-card">
          <div className="stat-detail-header">
            <DollarSign size={20} />
            <h3>Revenue & Bookings</h3>
          </div>
          <div className="stat-detail-body">
            <StatRow label="Total Bookings" value={data.total_bookings} />
            <StatRow label="Total Revenue" value={`$${data.total_revenue}`} highlight="success" />
            <StatRow label="Pending Amount" value={`$${data.pending_amount}`} highlight="warning" />
          </div>
        </div>

        {/* Seat Inventory */}
        <div className="stat-detail-card">
          <div className="stat-detail-header">
            <Ticket size={20} />
            <h3>Seat Inventory</h3>
          </div>
          <div className="stat-detail-body">
            <StatRow label="Total Seats" value={totalSeats} />
            <StatRow label="Available" value={data.total_seats_available} highlight="success" />
            <StatRow label="Held" value={data.total_seats_held} highlight="warning" />
            <StatRow label="Sold" value={data.total_seats_sold} highlight="accent" />
            {totalSeats > 0 && (
              <div className="stat-progress">
                <div className="stat-progress-bar">
                  <div className="stat-progress-fill" style={{ width: `${soldPercentage}%` }} />
                </div>
                <span className="stat-progress-label">{soldPercentage}% sold</span>
              </div>
            )}
          </div>
        </div>

        {/* Tickets */}
        <div className="stat-detail-card">
          <div className="stat-detail-header">
            <Users size={20} />
            <h3>Ticket Sales</h3>
          </div>
          <div className="stat-detail-body">
            <StatRow label="Total Tickets Sold" value={data.total_tickets_sold} highlight="accent" />
            <div className="stat-insight">
              <span>Average per event</span>
              <strong>{Math.round(data.total_tickets_sold / Math.max(data.total_events, 1))}</strong>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

function StatCard({ 
  label, 
  value, 
  icon, 
  color 
}: { 
  label: string
  value: string | number
  icon: React.ReactNode
  color: 'purple' | 'blue' | 'green' | 'orange'
}) {
  return (
    <div className={`stat-card stat-card-${color}`}>
      <div className="stat-card-icon">{icon}</div>
      <div className="stat-card-content">
        <p className="stat-card-label">{label}</p>
        <p className="stat-card-value">{value}</p>
      </div>
    </div>
  )
}

function StatRow({
  label,
  value,
  highlight,
}: {
  label: string
  value: string | number
  highlight?: 'accent' | 'success' | 'warning' | 'muted'
}) {
  return (
    <div className="stat-row">
      <span className="stat-row-label">{label}</span>
      <span className={`stat-row-value ${highlight ? `stat-row-${highlight}` : ''}`}>{value}</span>
    </div>
  )
}
