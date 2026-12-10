import { useEffect, useMemo, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { LoadingState, ErrorState, EmptyState } from '../../components/Feedback'
import { ArrowLeft, TrendingUp, Users, DollarSign, Ticket, BarChart3, Calendar, Search, Download } from 'lucide-react'
import { api } from '../../api'
import { useAuth } from '../../auth/AuthProvider'
import type {
  EventDashboardStats,
  EventBuyer,
  EventBuyersListResponse,
  EventSessionRecord,
  OrganizerEvent,
} from '../../types/dashboards'

type TabType = 'overview' | 'buyers' | 'sessions' | 'analytics'

const PAGE_SIZE = 20

const TABS: Array<{ id: TabType; label: string; icon: typeof TrendingUp }> = [
  { id: 'overview', label: 'Overview', icon: TrendingUp },
  { id: 'buyers', label: 'Bookings / Buyers', icon: Users },
  { id: 'sessions', label: 'Sessions', icon: Calendar },
  { id: 'analytics', label: 'Analytics', icon: BarChart3 },
]

interface BuyerFilters {
  payment_status: string
  check_in_status: string
  booking_date_from: string
  booking_date_to: string
}

const EMPTY_FILTERS: BuyerFilters = {
  payment_status: '',
  check_in_status: '',
  booking_date_from: '',
  booking_date_to: '',
}

export default function EventManagementDashboard() {
  const { eventId } = useParams<{ eventId: string }>()
  const navigate = useNavigate()
  const { user } = useAuth()
  const [activeTab, setActiveTab] = useState<TabType>('overview')
  const [event, setEvent] = useState<OrganizerEvent | null>(null)
  const [stats, setStats] = useState<EventDashboardStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const numericEventId = eventId ? Number(eventId) : NaN
  const validEventId = Number.isInteger(numericEventId) && numericEventId > 0 ? numericEventId : null

  useEffect(() => {
    if (!validEventId) {
      setLoading(false)
      return
    }
    let cancelled = false
    setLoading(true)
    setError(null)

    // Event detail enriches the header but is not required for the tabs to work
    // (admins may not pass the organizer-only detail permission).
    api.organizerEvent(validEventId)
      .then(({ data }) => {
        if (!cancelled) setEvent(data as OrganizerEvent)
      })
      .catch(() => {
        if (!cancelled) setEvent(null)
      })

    api.eventDashboardStats(validEventId)
      .then(({ data }) => {
        if (!cancelled) setStats(data as EventDashboardStats)
      })
      .catch((err) => {
        if (!cancelled) {
          const statusCode = err?.response?.status
          setError(
            statusCode === 403
              ? 'You do not have permission to manage this event'
              : statusCode === 404
                ? 'Event not found'
                : err instanceof Error
                  ? err.message
                  : 'Failed to load event'
          )
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [validEventId])

  if (user && user.role !== 'organizer' && user.role !== 'admin') {
    return (
      <div className="content-wrap page-section">
        <ErrorState
          title="Access Denied"
          message="You must be an event organizer to access this dashboard"
        />
      </div>
    )
  }

  if (!validEventId) {
    return (
      <div className="content-wrap page-section">
        <ErrorState title="Invalid Event" message="A valid event ID is required" />
      </div>
    )
  }

  return (
    <main className="dashboard-layout">
      <div className="content-wrap">
        {/* Header */}
        <div className="dashboard-header">
          <button
            onClick={() => navigate('/organizer')}
            className="flex items-center gap-2 text-gray-600 hover:text-gray-900 mb-4"
          >
            <ArrowLeft size={20} />
            Back to My Events
          </button>
          <div className="flex items-start justify-between gap-4 flex-wrap">
            <div>
              <p className="eyebrow">EVENT MANAGEMENT</p>
              <h1>{event?.name || `Event #${validEventId}`}</h1>
              <p className="dashboard-subtitle">
                {event
                  ? `${event.venue?.name || 'Venue TBD'} · ${new Date(event.starts_at).toLocaleDateString()}`
                  : 'Manage bookings, buyers, and analytics'}
              </p>
            </div>
            {event && <EventStatusBadge status={event.status} />}
          </div>
        </div>

        {/* Tabs */}
        <div className="dashboard-tabs">
          {TABS.map(({ id, label, icon: Icon }) => (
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
          {error && <ErrorState title="Unable to load event" message={error} onRetry={() => window.location.reload()} />}
          {loading ? (
            <LoadingState label="Loading event data" />
          ) : (
            <>
              {activeTab === 'overview' && stats && <OverviewTab stats={stats} />}
              {activeTab === 'overview' && !stats && !error && (
                <EmptyState title="No statistics" description="No booking statistics are available for this event yet." />
              )}
              {activeTab === 'buyers' && <BuyersTab eventId={validEventId} />}
              {activeTab === 'sessions' && <SessionsTab eventId={validEventId} eventStatus={event?.status} />}
              {activeTab === 'analytics' && <AnalyticsTab stats={stats} />}
            </>
          )}
        </div>
      </div>
    </main>
  )
}

function EventStatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    draft: 'bg-yellow-100 text-yellow-800',
    pending_review: 'bg-orange-100 text-orange-800',
    published: 'bg-green-100 text-green-800',
    rejected: 'bg-red-100 text-red-800',
    completed: 'bg-blue-100 text-blue-800',
    cancelled: 'bg-red-100 text-red-800',
  }
  const labels: Record<string, string> = {
    draft: 'Draft',
    pending_review: 'Pending Review',
    published: 'Published',
    rejected: 'Rejected',
    completed: 'Completed',
    cancelled: 'Cancelled',
  }
  return (
    <span className={`px-3 py-1 rounded-full text-xs font-semibold whitespace-nowrap ${colors[status] || colors.draft}`}>
      {labels[status] || status}
    </span>
  )
}

function OverviewTab({ stats }: { stats: EventDashboardStats }) {
  return (
    <div className="dashboard-overview">
      <div className="stats-grid">
        <StatCard label="Total Bookings" value={stats.total_bookings} icon={<Ticket size={22} />} color="purple" />
        <StatCard label="Unique Buyers" value={stats.unique_buyers} icon={<Users size={22} />} color="blue" />
        <StatCard label="Tickets Sold" value={stats.tickets_sold} icon={<Ticket size={22} />} color="orange" />
        <StatCard label="Successful Revenue" value={`$${Number(stats.successful_revenue).toFixed(2)}`} icon={<DollarSign size={22} />} color="green" />
      </div>

      <div className="stats-detailed-grid">
        <div className="stat-detail-card">
          <div className="stat-detail-header">
            <TrendingUp size={20} />
            <h3>Booking Summary</h3>
          </div>
          <div className="stat-detail-body">
            <StatRow label="Total Bookings" value={stats.total_bookings} />
            <StatRow label="Unique Buyers" value={stats.unique_buyers} highlight="accent" />
            <StatRow label="Tickets Sold" value={stats.tickets_sold} />
            <StatRow label="Refunded Bookings" value={stats.refunded_bookings} highlight="muted" />
          </div>
        </div>

        <div className="stat-detail-card">
          <div className="stat-detail-header">
            <DollarSign size={20} />
            <h3>Revenue</h3>
          </div>
          <div className="stat-detail-body">
            <StatRow label="Successful Revenue" value={`$${Number(stats.successful_revenue).toFixed(2)}`} highlight="success" />
            <StatRow label="Pending Payments" value={`$${Number(stats.pending_payments).toFixed(2)}`} highlight="warning" />
          </div>
        </div>

        <div className="stat-detail-card">
          <div className="stat-detail-header">
            <Ticket size={20} />
            <h3>Check-in Status</h3>
          </div>
          <div className="stat-detail-body">
            <StatRow label="Checked-in Tickets" value={stats.checked_in_tickets} highlight="success" />
            <StatRow label="Pending Check-in" value={Math.max(0, stats.tickets_sold - stats.checked_in_tickets)} />
          </div>
        </div>
      </div>
    </div>
  )
}

function BuyersTab({ eventId }: { eventId: number }) {
  const [buyers, setBuyers] = useState<EventBuyer[]>([])
  const [totalCount, setTotalCount] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [filters, setFilters] = useState<BuyerFilters>(EMPTY_FILTERS)
  const [page, setPage] = useState(1)

  // Debounce search input so each keystroke doesn't fire a request
  useEffect(() => {
    const timer = setTimeout(() => {
      setSearch(searchInput.trim())
      setPage(1)
    }, 400)
    return () => clearTimeout(timer)
  }, [searchInput])

  useEffect(() => {
    let cancelled = false
    const fetchBuyers = async () => {
      try {
        setLoading(true)
        setError(null)
        const params: NonNullable<Parameters<typeof api.eventBuyers>[1]> = { page, page_size: PAGE_SIZE }
        if (search) params.search = search
        if (filters.payment_status) params.payment_status = filters.payment_status
        if (filters.check_in_status) params.check_in_status = filters.check_in_status
        if (filters.booking_date_from) params.booking_date_from = filters.booking_date_from
        if (filters.booking_date_to) params.booking_date_to = filters.booking_date_to

        const { data } = await api.eventBuyers(eventId, params)
        if (cancelled) return
        const payload = data as EventBuyersListResponse
        setBuyers(payload.results || [])
        setTotalCount(payload.count ?? (payload.results || []).length)
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load buyers')
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    fetchBuyers()
    return () => {
      cancelled = true
    }
  }, [eventId, page, search, filters])

  const updateFilter = (key: keyof BuyerFilters, value: string) => {
    setFilters((prev) => ({ ...prev, [key]: value }))
    setPage(1)
  }

  const handleExport = async () => {
    try {
      const params: Record<string, string> = { export: 'csv' }
      if (search) params.search = search
      if (filters.payment_status) params.payment_status = filters.payment_status
      if (filters.check_in_status) params.check_in_status = filters.check_in_status
      if (filters.booking_date_from) params.booking_date_from = filters.booking_date_from
      if (filters.booking_date_to) params.booking_date_to = filters.booking_date_to

      const response = await api.get(`/organizer/events/${eventId}/buyers/`, {
        params,
        responseType: 'blob',
      })
      const blob = new Blob([response.data], { type: 'text/csv' })
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `buyers_${eventId}_${new Date().toISOString().split('T')[0]}.csv`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      window.URL.revokeObjectURL(url)
    } catch (err) {
      console.error('Export failed:', err)
    }
  }

  const totalPages = Math.max(1, Math.ceil(totalCount / PAGE_SIZE))

  return (
    <div className="space-y-6">
      {/* Search + filters */}
      <div className="bg-white rounded-lg shadow p-4">
        <div className="flex flex-col lg:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" size={18} />
            <input
              type="text"
              placeholder="Search by name, email, or booking ID..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <select
            value={filters.payment_status}
            onChange={(e) => updateFilter('payment_status', e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="">All payment statuses</option>
            <option value="succeeded">Succeeded</option>
            <option value="pending">Pending</option>
            <option value="failed">Failed</option>
          </select>
          <select
            value={filters.check_in_status}
            onChange={(e) => updateFilter('check_in_status', e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="">All check-in statuses</option>
            <option value="checked_in">Checked in</option>
            <option value="not_checked_in">Not checked in</option>
          </select>
          <input
            type="date"
            value={filters.booking_date_from}
            onChange={(e) => updateFilter('booking_date_from', e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            title="Booking date from"
          />
          <input
            type="date"
            value={filters.booking_date_to}
            onChange={(e) => updateFilter('booking_date_to', e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            title="Booking date to"
          />
          <button
            onClick={handleExport}
            className="flex items-center justify-center gap-2 px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
          >
            <Download size={18} />
            Export CSV
          </button>
        </div>
      </div>

      {/* Buyers Table */}
      {loading ? (
        <LoadingState label="Loading buyers" />
      ) : error ? (
        <ErrorState title="Error" message={error} />
      ) : buyers.length === 0 ? (
        <div className="bg-white rounded-lg shadow p-12 text-center">
          <p className="text-gray-600">No buyers found for this event</p>
        </div>
      ) : (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Buyer</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Contact</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Booking</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Tickets</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Seats</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Amount</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Payment</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Check-in</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {buyers.map((buyer) => (
                  <tr key={`${buyer.buyer_id}-${buyer.booking_id}`} className="hover:bg-gray-50">
                    <td className="px-6 py-4 text-sm font-medium text-gray-900">{buyer.buyer_name}</td>
                    <td className="px-6 py-4 text-sm text-gray-600">
                      <div>{buyer.email}</div>
                      {buyer.phone && <div className="text-xs text-gray-400">{buyer.phone}</div>}
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-900">
                      <div>#{buyer.booking_id}</div>
                      <div className="text-xs text-gray-500">{new Date(buyer.booking_date).toLocaleDateString()}</div>
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-900">
                      <div>{buyer.tickets_purchased} ticket{buyer.tickets_purchased === 1 ? '' : 's'}</div>
                      {buyer.ticket_categories?.length > 0 && (
                        <div className="text-xs text-gray-500">{buyer.ticket_categories.join(', ')}</div>
                      )}
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-600">
                      {buyer.seat_numbers?.length > 0 ? buyer.seat_numbers.join(', ') : '-'}
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-900">${Number(buyer.total_amount).toFixed(2)}</td>
                    <td className="px-6 py-4 text-sm">
                      <span
                        className={`px-2 py-1 rounded-full text-xs font-semibold ${
                          buyer.payment_status === 'succeeded'
                            ? 'bg-green-100 text-green-800'
                            : buyer.payment_status === 'pending'
                              ? 'bg-yellow-100 text-yellow-800'
                              : buyer.payment_status === 'failed'
                                ? 'bg-red-100 text-red-800'
                                : 'bg-gray-100 text-gray-800'
                        }`}
                      >
                        {buyer.payment_status || 'N/A'}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-600">{buyer.check_in_summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          {totalCount > 0 && (
            <div className="px-6 py-4 border-t border-gray-200 flex items-center justify-between">
              <p className="text-sm text-gray-600">
                Page {page} of {totalPages} · {totalCount} booking{totalCount === 1 ? '' : 's'}
              </p>
              <div className="flex gap-2">
                <button
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page <= 1}
                  className="px-4 py-2 border border-gray-300 rounded-lg disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-50"
                >
                  Previous
                </button>
                <button
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  disabled={page >= totalPages}
                  className="px-4 py-2 border border-gray-300 rounded-lg disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-50"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function SessionsTab({ eventId, eventStatus }: { eventId: number; eventStatus?: string }) {
  const [sessions, setSessions] = useState<EventSessionRecord[] | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    const fetchSessions = async () => {
      try {
        setLoading(true)
        setError(null)
        const { data } = await api.eventSessions(eventId)
        if (!cancelled) setSessions(Array.isArray(data) ? data : (data as any).results || [])
      } catch (err) {
        if (!cancelled) {
          const statusCode = (err as any)?.response?.status
          setSessions([])
          setError(
            statusCode === 404
              ? 'Sessions are only listed for published events.'
              : err instanceof Error
                ? err.message
                : 'Failed to load sessions'
          )
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    fetchSessions()
    return () => {
      cancelled = true
    }
  }, [eventId])

  if (loading) return <LoadingState label="Loading sessions" />

  return (
    <div className="space-y-6">
      {error && <ErrorState title="Sessions unavailable" message={error} />}
      {!loading && sessions && sessions.length === 0 && !error && (
        <EmptyState
          title="No sessions"
          description={
            eventStatus && eventStatus !== 'published'
              ? 'This event has no published sessions yet.'
              : 'No sessions have been created for this event.'
          }
        />
      )}
      {sessions && sessions.length > 0 && (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Session</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Space</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Starts</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Ends</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Seating</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {sessions.map((session) => (
                  <tr key={session.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4 text-sm font-medium text-gray-900">#{session.id}</td>
                    <td className="px-6 py-4 text-sm text-gray-600">
                      {session.space?.name || '-'}
                      {session.space?.capacity ? (
                        <span className="text-xs text-gray-400"> · cap {session.space.capacity}</span>
                      ) : null}
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-600">{new Date(session.starts_at).toLocaleString()}</td>
                    <td className="px-6 py-4 text-sm text-gray-600">{new Date(session.ends_at).toLocaleString()}</td>
                    <td className="px-6 py-4 text-sm text-gray-600 capitalize">{(session.seating_mode || '').replace(/_/g, ' ') || '-'}</td>
                    <td className="px-6 py-4 text-sm">
                      <span className="px-2 py-1 rounded-full text-xs font-semibold bg-gray-100 text-gray-800 capitalize">
                        {session.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

function AnalyticsTab({ stats }: { stats: EventDashboardStats | null }) {
  const metrics = useMemo(() => {
    if (!stats) return null
    const revenue = Number(stats.successful_revenue) || 0
    const pending = Number(stats.pending_payments) || 0
    const ticketsSold = stats.tickets_sold || 0
    const totalBookings = stats.total_bookings || 0
    const checkedIn = stats.checked_in_tickets || 0
    return {
      checkInRate: ticketsSold > 0 ? Math.round((checkedIn / ticketsSold) * 100) : 0,
      revenuePerTicket: ticketsSold > 0 ? revenue / ticketsSold : 0,
      avgBookingValue: totalBookings > 0 ? revenue / totalBookings : 0,
      pendingShare: revenue + pending > 0 ? Math.round((pending / (revenue + pending)) * 100) : 0,
      refundedShare: totalBookings > 0 ? Math.round((stats.refunded_bookings / totalBookings) * 100) : 0,
      ticketsPerBooking: totalBookings > 0 ? (ticketsSold / totalBookings).toFixed(1) : '0',
    }
  }, [stats])

  if (!stats || !metrics) {
    return (
      <EmptyState title="No analytics yet" description="Analytics will appear once bookings exist for this event." />
    )
  }

  return (
    <div className="dashboard-overview space-y-6">
      <div className="stats-grid">
        <StatCard label="Check-in Rate" value={`${metrics.checkInRate}%`} icon={<Ticket size={22} />} color="green" />
        <StatCard label="Revenue / Ticket" value={`$${metrics.revenuePerTicket.toFixed(2)}`} icon={<DollarSign size={22} />} color="blue" />
        <StatCard label="Avg Booking Value" value={`$${metrics.avgBookingValue.toFixed(2)}`} icon={<TrendingUp size={22} />} color="purple" />
        <StatCard label="Tickets / Booking" value={metrics.ticketsPerBooking} icon={<Users size={22} />} color="orange" />
      </div>

      <div className="stats-detailed-grid">
        <div className="stat-detail-card">
          <div className="stat-detail-header">
            <Ticket size={20} />
            <h3>Check-in Progress</h3>
          </div>
          <div className="stat-detail-body">
            <StatRow label="Checked-in" value={stats.checked_in_tickets} highlight="success" />
            <StatRow label="Outstanding" value={Math.max(0, stats.tickets_sold - stats.checked_in_tickets)} />
            <div className="stat-progress">
              <div className="stat-progress-bar">
                <div className="stat-progress-fill" style={{ width: `${metrics.checkInRate}%` }} />
              </div>
              <span className="stat-progress-label">{metrics.checkInRate}% checked in</span>
            </div>
          </div>
        </div>

        <div className="stat-detail-card">
          <div className="stat-detail-header">
            <DollarSign size={20} />
            <h3>Revenue Health</h3>
          </div>
          <div className="stat-detail-body">
            <StatRow label="Successful Revenue" value={`$${Number(stats.successful_revenue).toFixed(2)}`} highlight="success" />
            <StatRow label="Pending Payments" value={`$${Number(stats.pending_payments).toFixed(2)}`} highlight="warning" />
            <StatRow label="Pending Share" value={`${metrics.pendingShare}%`} />
          </div>
        </div>

        <div className="stat-detail-card">
          <div className="stat-detail-header">
            <BarChart3 size={20} />
            <h3>Booking Outcomes</h3>
          </div>
          <div className="stat-detail-body">
            <StatRow label="Total Bookings" value={stats.total_bookings} />
            <StatRow label="Unique Buyers" value={stats.unique_buyers} highlight="accent" />
            <StatRow label="Refunded Bookings" value={stats.refunded_bookings} highlight="muted" />
            <StatRow label="Refund Rate" value={`${metrics.refundedShare}%`} />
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
  color,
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
