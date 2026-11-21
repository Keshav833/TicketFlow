import { useEffect, useState } from 'react'
import { useAuth } from '../../auth/AuthProvider'
import { LoadingState, ErrorState } from '../../components/Feedback'
import { Plus, TrendingUp, Ticket, AlertCircle } from 'lucide-react'
import type { OrganizerDashboardStats, OrganizerEvent } from '../../types/dashboards'
import OrganizerEventList from '../../components/dashboards/OrganizerEventList'
import OrganizerEventForm from '../../components/dashboards/OrganizerEventForm'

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
      return
    }

    Promise.all([fetchStats(), fetchEvents()]).finally(() => setLoading(false))
  }, [user])

  const fetchStats = async () => {
    try {
      const response = await fetch('/api/organizer/dashboard/stats/', {
        headers: { 'Authorization': `Bearer ${localStorage.getItem('access_token')}` },
      })
      if (!response.ok) throw new Error('Failed to load stats')
      const data = await response.json()
      setStats(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load stats')
    }
  }

  const fetchEvents = async () => {
    try {
      const response = await fetch('/api/organizer/events/', {
        headers: { 'Authorization': `Bearer ${localStorage.getItem('access_token')}` },
      })
      if (!response.ok) throw new Error('Failed to load events')
      const data = await response.json()
      setEvents(data.results || data)
    } catch (err) {
      // Silently fail for events
    }
  }

  if (!user || (user.role !== 'organizer' && user.role !== 'admin')) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <ErrorState
          title="Access Denied"
          message="You must be an event organizer to access this dashboard"
        />
      </div>
    )
  }

  return (
    <main className="min-h-screen bg-gray-50 py-8">
      <div className="max-w-7xl mx-auto px-4">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-gray-900">Organizer Dashboard</h1>
          <p className="text-gray-600 mt-2">Manage your events and bookings</p>
        </div>

        {/* Tabs */}
        <div className="flex gap-2 mb-6 border-b border-gray-200">
          {(
            [
              { id: 'overview' as TabType, label: 'Overview', icon: TrendingUp },
              { id: 'events' as TabType, label: 'Events', icon: Ticket },
              { id: 'create' as TabType, label: 'Create Event', icon: Plus },
            ] as const
          ).map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setActiveTab(id)}
              className={`px-4 py-2 font-medium flex items-center gap-2 border-b-2 -mb-0.5 ${
                activeTab === id
                  ? 'text-blue-600 border-blue-600'
                  : 'text-gray-600 border-transparent hover:text-gray-900'
              }`}
            >
              <Icon className="w-4 h-4" />
              {label}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="mt-6">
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
  return (
    <div className="space-y-6">
      {/* Key Metrics Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Events" value={data.total_events} />
        <StatCard label="Upcoming" value={data.upcoming_events} />
        <StatCard label="Total Revenue" value={`$${data.total_revenue}`} />
        <StatCard label="Tickets Sold" value={data.total_tickets_sold} />
      </div>

      {/* Detailed Stats */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Events Overview */}
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="font-semibold text-gray-900 mb-4">Events</h3>
          <div className="space-y-3">
            <StatRow label="Total Events" value={data.total_events} />
            <StatRow label="Upcoming" value={data.upcoming_events} />
            <StatRow label="Past Events" value={data.past_events} />
            <StatRow label="Cancelled" value={data.cancelled_events} />
          </div>
        </div>

        {/* Revenue & Bookings */}
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="font-semibold text-gray-900 mb-4">Revenue & Bookings</h3>
          <div className="space-y-3">
            <StatRow label="Total Bookings" value={data.total_bookings} />
            <StatRow label="Total Revenue" value={`$${data.total_revenue}`} />
            <StatRow label="Pending Amount" value={`$${data.pending_amount}`} />
          </div>
        </div>

        {/* Seat Inventory */}
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="font-semibold text-gray-900 mb-4">Seat Inventory</h3>
          <div className="space-y-3">
            <StatRow label="Total Seats" value={data.total_seats_available + data.total_seats_sold + data.total_seats_held} />
            <StatRow label="Available" value={data.total_seats_available} highlight="green" />
            <StatRow label="Held" value={data.total_seats_held} highlight="yellow" />
            <StatRow label="Sold" value={data.total_seats_sold} highlight="blue" />
          </div>
        </div>

        {/* Tickets */}
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="font-semibold text-gray-900 mb-4">Ticket Sales</h3>
          <div className="space-y-3">
            <StatRow label="Total Tickets Sold" value={data.total_tickets_sold} />
            <div className="text-sm text-gray-600">
              Average per event: {Math.round(data.total_tickets_sold / Math.max(data.total_events, 1))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

function StatCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="bg-white rounded-lg shadow p-6">
      <p className="text-gray-600 text-sm font-medium mb-2">{label}</p>
      <p className="text-2xl font-bold text-gray-900">{value}</p>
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
  highlight?: 'green' | 'yellow' | 'blue'
}) {
  const colorClass = {
    green: 'text-green-600',
    yellow: 'text-yellow-600',
    blue: 'text-blue-600',
  }[highlight || 'gray'] || 'text-gray-900'

  return (
    <div className="flex justify-between items-center">
      <span className="text-gray-600">{label}</span>
      <span className={`font-semibold ${colorClass}`}>{value}</span>
    </div>
  )
}
