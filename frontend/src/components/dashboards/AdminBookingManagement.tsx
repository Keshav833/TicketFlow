import { useEffect, useState } from 'react'
import { Search } from 'lucide-react'
import { api } from '../../api'
import { LoadingState, ErrorState, EmptyState } from '../Feedback'
import type { AdminBookingRecord } from '../../types/dashboards'

const BOOKING_STATUSES = [
  '',
  'confirmed',
  'held',
  'payment_pending',
  'cancelled',
  'refunded',
  'expired',
]

export default function AdminBookingManagement() {
  const [bookings, setBookings] = useState<AdminBookingRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [page, setPage] = useState(1)
  const [totalCount, setTotalCount] = useState(0)
  const [hasNext, setHasNext] = useState(false)
  const [hasPrev, setHasPrev] = useState(false)

  useEffect(() => {
    fetchBookings()
  }, [search, statusFilter, page])

  const fetchBookings = async () => {
    try {
      setLoading(true)
      const params: Record<string, any> = { page }
      if (statusFilter) params.status = statusFilter
      if (search.trim()) params.search = search.trim()

      const { data } = await api.adminAllBookings(params)
      if (Array.isArray(data)) {
        setBookings(data)
        setTotalCount(data.length)
        setHasNext(false)
        setHasPrev(false)
      } else {
        setBookings(data.results || [])
        setTotalCount(data.count || 0)
        setHasNext(Boolean(data.next))
        setHasPrev(Boolean(data.previous))
      }
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load bookings')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Search & Status Filter */}
      <div className="bg-white rounded-lg shadow p-4 space-y-4">
        <div className="relative">
          <Search className="absolute left-3 top-2.5 w-5 h-5 text-gray-400" />
          <input
            type="text"
            placeholder="Search by booking ID, customer username/email, or event name..."
            value={search}
            onChange={(e) => {
              setPage(1)
              setSearch(e.target.value)
            }}
            className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div className="flex gap-2 flex-wrap">
          {BOOKING_STATUSES.map((status) => (
            <button
              key={status || 'all'}
              onClick={() => {
                setPage(1)
                setStatusFilter(status)
              }}
              className={`px-3 py-1.5 rounded-lg text-sm font-medium capitalize ${
                statusFilter === status
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
              }`}
            >
              {status ? status.replace('_', ' ') : 'All'}
            </button>
          ))}
        </div>
      </div>

      {error && <ErrorState title="Error" message={error} />}

      {loading ? (
        <LoadingState label="Loading bookings" />
      ) : bookings.length === 0 ? (
        <EmptyState
          title="No bookings found"
          description="No bookings match the selected filters."
        />
      ) : (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-200">
            <h2 className="text-lg font-semibold text-gray-900">All Bookings ({totalCount})</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Booking</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Customer</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Event & Seats</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Status</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Amount</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {bookings.map((b) => (
                  <tr key={b.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4 font-mono text-sm font-semibold text-gray-900">#{b.id}</td>
                    <td className="px-6 py-4 text-sm">
                      <p className="font-medium text-gray-900">{b.customer.username}</p>
                      <p className="text-xs text-gray-500">{b.customer.email}</p>
                    </td>
                    <td className="px-6 py-4 text-sm">
                      {b.event ? (
                        <>
                          <p className="font-medium text-gray-900">{b.event.name}</p>
                          <p className="text-xs text-gray-500">
                            Seats: {b.items.map((i) => `${i.seat} (${i.tier_name})`).join(', ') || '—'}
                          </p>
                        </>
                      ) : (
                        <span className="text-gray-400">—</span>
                      )}
                    </td>
                    <td className="px-6 py-4">
                      <BookingStatusBadge status={b.status} label={b.status_display} />
                      {b.refund_status && (
                        <p className="text-xs text-gray-500 mt-1">Refund: {b.refund_status}</p>
                      )}
                    </td>
                    <td className="px-6 py-4 text-sm font-semibold text-gray-900">₹{b.total_amount}</td>
                    <td className="px-6 py-4 text-sm text-gray-600">
                      {new Date(b.created_at).toLocaleString()}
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
    </div>
  )
}

function BookingStatusBadge({ status, label }: { status: string; label: string }) {
  const colors: Record<string, string> = {
    confirmed: 'bg-green-100 text-green-800',
    held: 'bg-amber-100 text-amber-800',
    payment_pending: 'bg-blue-100 text-blue-800',
    cancelled: 'bg-red-100 text-red-800',
    refunded: 'bg-purple-100 text-purple-800',
    refund_pending: 'bg-purple-50 text-purple-700',
    expired: 'bg-gray-100 text-gray-700',
  }
  return (
    <span className={`px-2.5 py-1 rounded-full text-xs font-semibold ${colors[status] || 'bg-gray-100 text-gray-800'}`}>
      {label}
    </span>
  )
}
