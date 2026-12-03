import { useEffect, useState } from 'react'
import {
  Search,
  Calendar,
  MapPin,
  Building2,
  Eye,
  X,
  Users,
  Ticket,
  DollarSign,
  ShieldCheck,
  CheckCircle2,
} from 'lucide-react'
import { api } from '../../api'
import { LoadingState, ErrorState, EmptyState } from '../Feedback'
import type { AdminEventDetail, AdminEventSummary } from '../../types/dashboards'

export default function AdminEventManagement() {
  const [events, setEvents] = useState<AdminEventSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [timeStatus, setTimeStatus] = useState<'all' | 'upcoming' | 'ongoing' | 'past'>('all')
  const [page, setPage] = useState(1)
  const [totalCount, setTotalCount] = useState(0)
  const [hasNext, setHasNext] = useState(false)
  const [hasPrev, setHasPrev] = useState(false)

  const [selectedEvent, setSelectedEvent] = useState<AdminEventDetail | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState<string | null>(null)

  useEffect(() => {
    fetchEvents()
  }, [search, timeStatus, page])

  const fetchEvents = async () => {
    try {
      setLoading(true)
      const params: Record<string, any> = { page }
      if (timeStatus !== 'all') params.time_status = timeStatus
      if (search.trim()) params.search = search.trim()

      const { data } = await api.adminAllEvents(params)
      if (Array.isArray(data)) {
        setEvents(data)
        setTotalCount(data.length)
        setHasNext(false)
        setHasPrev(false)
      } else {
        setEvents(data.results || [])
        setTotalCount(data.count || 0)
        setHasNext(Boolean(data.next))
        setHasPrev(Boolean(data.previous))
      }
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load events')
    } finally {
      setLoading(false)
    }
  }

  const openEventDetail = async (eventId: number) => {
    try {
      setDetailLoading(true)
      setDetailError(null)
      const { data } = await api.adminEventDetail(eventId)
      setSelectedEvent(data)
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Failed to load event details')
    } finally {
      setDetailLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Search & Filters */}
      <div className="bg-white rounded-lg shadow p-4 flex flex-col md:flex-row gap-4 justify-between items-stretch md:items-center">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-2.5 w-5 h-5 text-gray-400" />
          <input
            type="text"
            placeholder="Search events by name, venue, city, or organizer..."
            value={search}
            onChange={(e) => {
              setPage(1)
              setSearch(e.target.value)
            }}
            className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div className="flex gap-2 flex-wrap">
          {(['all', 'upcoming', 'ongoing', 'past'] as const).map((filter) => (
            <button
              key={filter}
              onClick={() => {
                setPage(1)
                setTimeStatus(filter)
              }}
              className={`px-3 py-2 rounded-lg text-sm font-medium capitalize ${
                timeStatus === filter
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
              }`}
            >
              {filter}
            </button>
          ))}
        </div>
      </div>

      {error && <ErrorState title="Error" message={error} />}
      {detailError && <ErrorState title="Event Detail Error" message={detailError} />}

      {loading ? (
        <LoadingState label="Loading all events" />
      ) : events.length === 0 ? (
        <EmptyState
          title="No events found"
          description="No events match your current search or filter criteria."
        />
      ) : (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between">
            <h2 className="text-lg font-semibold text-gray-900">
              All Platform Events ({totalCount})
            </h2>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Event</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Organizer</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Venue</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Seats</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Bookings / Revenue</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Status</th>
                  <th className="px-6 py-3 text-right text-xs font-semibold text-gray-600 uppercase">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {events.map((ev) => (
                  <tr key={ev.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4">
                      <p className="font-semibold text-gray-900">{ev.name}</p>
                      <p className="text-xs text-gray-500 flex items-center gap-1 mt-1">
                        <Calendar className="w-3.5 h-3.5" />
                        {new Date(ev.starts_at).toLocaleString()}
                      </p>
                    </td>
                    <td className="px-6 py-4 text-sm">
                      {ev.organizer ? (
                        <div>
                          <p className="font-medium text-gray-900 flex items-center gap-1">
                            <Building2 className="w-3.5 h-3.5 text-gray-400" />
                            {ev.organizer.organization_name}
                            {ev.organizer.verified && (
                              <CheckCircle2 className="w-3.5 h-3.5 text-blue-600" aria-label="Verified organizer" />
                            )}
                          </p>
                          <p className="text-xs text-gray-500">@{ev.organizer.username}</p>
                        </div>
                      ) : (
                        <span className="text-gray-400">Unassigned</span>
                      )}
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-700">
                      <p className="font-medium">{ev.venue.name}</p>
                      <p className="text-xs text-gray-500 flex items-center gap-1">
                        <MapPin className="w-3 h-3" />
                        {ev.venue.city}
                      </p>
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-700">
                      <p className="font-medium">
                        {ev.seat_stats.sold} / {ev.seat_stats.total} sold
                      </p>
                      <p className="text-xs text-gray-500">
                        {ev.seat_stats.available} avail · {ev.seat_stats.held} held
                      </p>
                    </td>
                    <td className="px-6 py-4 text-sm">
                      <p className="font-semibold text-gray-900">₹{ev.booking_stats.revenue}</p>
                      <p className="text-xs text-gray-500">
                        {ev.booking_stats.confirmed} confirmed / {ev.booking_stats.total} total
                      </p>
                    </td>
                    <td className="px-6 py-4">
                      <PhaseBadge phase={ev.phase} />
                    </td>
                    <td className="px-6 py-4 text-right">
                      <button
                        onClick={() => openEventDetail(ev.id)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-50 text-blue-700 rounded-lg text-sm font-medium hover:bg-blue-100"
                      >
                        <Eye className="w-4 h-4" />
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {(hasPrev || hasNext) && (
            <div className="px-6 py-4 border-t border-gray-200 flex items-center justify-between">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={!hasPrev}
                className="px-3 py-1.5 border rounded-lg text-sm disabled:opacity-50"
              >
                Previous
              </button>
              <span className="text-sm text-gray-600">Page {page}</span>
              <button
                onClick={() => setPage((p) => p + 1)}
                disabled={!hasNext}
                className="px-3 py-1.5 border rounded-lg text-sm disabled:opacity-50"
              >
                Next
              </button>
            </div>
          )}
        </div>
      )}

      {/* Event Detail Modal */}
      {(detailLoading || selectedEvent) && (
        <div
          className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50"
          role="dialog"
          aria-modal="true"
          aria-label="Event full details"
        >
          <div className="bg-white rounded-xl max-w-4xl w-full max-h-[90vh] overflow-y-auto shadow-xl">
            <div className="sticky top-0 bg-white border-b border-gray-200 px-6 py-4 flex items-center justify-between">
              <div>
                <h3 className="text-xl font-bold text-gray-900">
                  {selectedEvent ? selectedEvent.name : 'Loading Event...'}
                </h3>
                {selectedEvent && (
                  <p className="text-sm text-gray-500">
                    Event #{selectedEvent.id} · {selectedEvent.venue.name}, {selectedEvent.venue.city}
                  </p>
                )}
              </div>
              <button
                onClick={() => setSelectedEvent(null)}
                className="p-2 text-gray-400 hover:text-gray-700 rounded-lg"
                aria-label="Close event details"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {detailLoading ? (
              <div className="p-8">
                <LoadingState label="Loading event details" />
              </div>
            ) : selectedEvent ? (
              <div className="p-6 space-y-6">
                {/* Summary KPIs */}
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <MiniStat
                    icon={<DollarSign className="w-4 h-4 text-green-600" />}
                    label="Confirmed Revenue"
                    value={`₹${selectedEvent.revenue}`}
                  />
                  <MiniStat
                    icon={<Ticket className="w-4 h-4 text-blue-600" />}
                    label="Seats Sold"
                    value={`${selectedEvent.seat_stats.sold} / ${selectedEvent.seat_stats.total}`}
                  />
                  <MiniStat
                    icon={<ShieldCheck className="w-4 h-4 text-purple-600" />}
                    label="Gate Scans"
                    value={`${selectedEvent.scan_stats.valid} valid / ${selectedEvent.scan_stats.total} total`}
                  />
                  <MiniStat
                    icon={<Users className="w-4 h-4 text-amber-600" />}
                    label="Assigned Staff"
                    value={selectedEvent.staff_assignments.length}
                  />
                </div>

                {/* Organizer & Venue */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="border border-gray-200 rounded-lg p-4">
                    <h4 className="font-semibold text-gray-900 mb-2">Venue & Schedule</h4>
                    <p className="text-sm text-gray-700 font-medium">{selectedEvent.venue.name}</p>
                    <p className="text-xs text-gray-500">{selectedEvent.venue.address}, {selectedEvent.venue.city}</p>
                    <p className="text-xs text-gray-600 mt-2">
                      Starts: {new Date(selectedEvent.starts_at).toLocaleString()}
                    </p>
                    <p className="text-xs text-gray-600">
                      Ends: {new Date(selectedEvent.ends_at).toLocaleString()}
                    </p>
                  </div>

                  <div className="border border-gray-200 rounded-lg p-4">
                    <h4 className="font-semibold text-gray-900 mb-2">Organizer</h4>
                    {selectedEvent.organizer ? (
                      <>
                        <p className="text-sm font-medium text-gray-900">
                          {selectedEvent.organizer.organization_name}{' '}
                          {selectedEvent.organizer.verified && (
                            <span className="text-xs text-blue-600 font-semibold">(Verified)</span>
                          )}
                        </p>
                        <p className="text-xs text-gray-500">
                          @{selectedEvent.organizer.username} · {selectedEvent.organizer.email}
                        </p>
                        {selectedEvent.organizer.bio && (
                          <p className="text-xs text-gray-600 mt-2">{selectedEvent.organizer.bio}</p>
                        )}
                      </>
                    ) : (
                      <p className="text-sm text-gray-500">No organizer attached</p>
                    )}
                  </div>
                </div>

                {selectedEvent.description && (
                  <div className="border border-gray-200 rounded-lg p-4">
                    <h4 className="font-semibold text-gray-900 mb-1">Description</h4>
                    <p className="text-sm text-gray-700 whitespace-pre-line">{selectedEvent.description}</p>
                  </div>
                )}

                {/* Ticket Tiers */}
                <div>
                  <h4 className="font-semibold text-gray-900 mb-3">Ticket Tiers</h4>
                  {selectedEvent.ticket_tiers.length === 0 ? (
                    <p className="text-sm text-gray-500">No ticket tiers configured.</p>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      {selectedEvent.ticket_tiers.map((tier) => (
                        <div key={tier.id} className="border border-gray-200 rounded-lg p-3">
                          <div className="flex justify-between items-center">
                            <span className="font-medium text-gray-900">{tier.name}</span>
                            <span className="font-semibold text-blue-600">₹{tier.price}</span>
                          </div>
                          <p className="text-xs text-gray-500 mt-1">
                            {tier.sold_seats} / {tier.total_seats} seats sold
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Staff Assignments */}
                <div>
                  <h4 className="font-semibold text-gray-900 mb-3">Event Staff ({selectedEvent.staff_assignments.length})</h4>
                  {selectedEvent.staff_assignments.length === 0 ? (
                    <p className="text-sm text-gray-500">No staff assigned to this event.</p>
                  ) : (
                    <div className="border border-gray-200 rounded-lg overflow-hidden">
                      <table className="w-full text-sm">
                        <thead className="bg-gray-50">
                          <tr>
                            <th className="px-4 py-2 text-left text-gray-600">Staff</th>
                            <th className="px-4 py-2 text-left text-gray-600">Role</th>
                            <th className="px-4 py-2 text-left text-gray-600">Status</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-200">
                          {selectedEvent.staff_assignments.map((s) => (
                            <tr key={s.id}>
                              <td className="px-4 py-2">
                                {s.username ? `@${s.username}` : s.email}
                              </td>
                              <td className="px-4 py-2">{s.role_display}</td>
                              <td className="px-4 py-2">{s.status_display}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                {/* Recent Bookings */}
                <div>
                  <h4 className="font-semibold text-gray-900 mb-3">Recent Bookings ({selectedEvent.recent_bookings.length})</h4>
                  {selectedEvent.recent_bookings.length === 0 ? (
                    <p className="text-sm text-gray-500">No bookings for this event yet.</p>
                  ) : (
                    <div className="border border-gray-200 rounded-lg overflow-hidden">
                      <table className="w-full text-sm">
                        <thead className="bg-gray-50">
                          <tr>
                            <th className="px-4 py-2 text-left text-gray-600">Booking</th>
                            <th className="px-4 py-2 text-left text-gray-600">Customer</th>
                            <th className="px-4 py-2 text-left text-gray-600">Seats</th>
                            <th className="px-4 py-2 text-left text-gray-600">Status</th>
                            <th className="px-4 py-2 text-right text-gray-600">Total</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-200">
                          {selectedEvent.recent_bookings.map((b) => (
                            <tr key={b.id}>
                              <td className="px-4 py-2 font-mono">#{b.id}</td>
                              <td className="px-4 py-2">
                                {b.customer_username}
                                <span className="block text-xs text-gray-500">{b.customer_email}</span>
                              </td>
                              <td className="px-4 py-2">{b.seats.join(', ') || '—'}</td>
                              <td className="px-4 py-2">{b.status_display}</td>
                              <td className="px-4 py-2 text-right font-semibold">₹{b.total_amount}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  )
}

function PhaseBadge({ phase }: { phase: 'upcoming' | 'ongoing' | 'past' }) {
  const styles = {
    upcoming: 'bg-blue-100 text-blue-800',
    ongoing: 'bg-green-100 text-green-800',
    past: 'bg-gray-100 text-gray-700',
  }
  return (
    <span className={`px-2.5 py-1 rounded-full text-xs font-semibold capitalize ${styles[phase]}`}>
      {phase}
    </span>
  )
}

function MiniStat({ icon, label, value }: { icon: React.ReactNode; label: string; value: string | number }) {
  return (
    <div className="bg-gray-50 rounded-lg p-3 border border-gray-200">
      <div className="flex items-center gap-2 text-xs text-gray-500 mb-1">
        {icon}
        <span>{label}</span>
      </div>
      <p className="text-lg font-bold text-gray-900">{value}</p>
    </div>
  )
}
