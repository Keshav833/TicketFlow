import { useEffect, useState } from 'react'
import { Search } from 'lucide-react'
import { api } from '../../api'
import { LoadingState, ErrorState, EmptyState } from '../Feedback'
import type { AdminTicketRecord } from '../../types/dashboards'

export default function AdminTicketManagement() {
  const [tickets, setTickets] = useState<AdminTicketRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [page, setPage] = useState(1)
  const [totalCount, setTotalCount] = useState(0)
  const [hasNext, setHasNext] = useState(false)
  const [hasPrev, setHasPrev] = useState(false)

  useEffect(() => {
    fetchTickets()
  }, [search, statusFilter, page])

  const fetchTickets = async () => {
    try {
      setLoading(true)
      const params: Record<string, any> = { page }
      if (statusFilter) params.status = statusFilter
      if (search.trim()) params.search = search.trim()

      const { data } = await api.adminAllTickets(params)
      if (Array.isArray(data)) {
        setTickets(data)
        setTotalCount(data.length)
        setHasNext(false)
        setHasPrev(false)
      } else {
        setTickets(data.results || [])
        setTotalCount(data.count || 0)
        setHasNext(Boolean(data.next))
        setHasPrev(Boolean(data.previous))
      }
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load tickets')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Search & Status Filter */}
      <div className="bg-white rounded-lg shadow p-4 flex flex-col md:flex-row gap-4 justify-between items-stretch md:items-center">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-2.5 w-5 h-5 text-gray-400" />
          <input
            type="text"
            placeholder="Search by ticket number, customer, or event..."
            value={search}
            onChange={(e) => {
              setPage(1)
              setSearch(e.target.value)
            }}
            className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div className="flex gap-2">
          {['', 'issued', 'used', 'cancelled'].map((status) => (
            <button
              key={status || 'all'}
              onClick={() => {
                setPage(1)
                setStatusFilter(status)
              }}
              className={`px-3 py-2 rounded-lg text-sm font-medium capitalize ${
                statusFilter === status
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
              }`}
            >
              {status || 'All'}
            </button>
          ))}
        </div>
      </div>

      {error && <ErrorState title="Error" message={error} />}

      {loading ? (
        <LoadingState label="Loading tickets" />
      ) : tickets.length === 0 ? (
        <EmptyState
          title="No tickets found"
          description="No issued tickets match your current filters."
        />
      ) : (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-200">
            <h2 className="text-lg font-semibold text-gray-900">All Tickets ({totalCount})</h2>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Ticket #</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Customer</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Event / Venue</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Seat / Tier</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Status</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Issued</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {tickets.map((t) => (
                  <tr key={t.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4 font-mono text-sm font-semibold text-gray-900">
                      {t.ticket_number}
                      <span className="block text-xs text-gray-500">Booking #{t.booking_id}</span>
                    </td>
                    <td className="px-6 py-4 text-sm">
                      <p className="font-medium text-gray-900">{t.customer_username}</p>
                      <p className="text-xs text-gray-500">{t.customer_email}</p>
                    </td>
                    <td className="px-6 py-4 text-sm">
                      <p className="font-medium text-gray-900">{t.event_name}</p>
                      <p className="text-xs text-gray-500">{t.venue_name}</p>
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-700">
                      <span className="font-semibold">{t.seat_row}{t.seat_number}</span>
                      <span className="text-xs text-gray-500 block">{t.tier_name} · ₹{t.price}</span>
                    </td>
                    <td className="px-6 py-4">
                      <TicketStatusBadge status={t.status} label={t.status_display} />
                      {t.used_at && (
                        <p className="text-xs text-gray-500 mt-1">
                          Used {new Date(t.used_at).toLocaleString()}
                        </p>
                      )}
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-600">
                      {new Date(t.issued_at).toLocaleDateString()}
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

function TicketStatusBadge({ status, label }: { status: string; label: string }) {
  const colors: Record<string, string> = {
    issued: 'bg-green-100 text-green-800',
    used: 'bg-blue-100 text-blue-800',
    cancelled: 'bg-red-100 text-red-800',
  }
  return (
    <span className={`px-2.5 py-1 rounded-full text-xs font-semibold ${colors[status] || 'bg-gray-100 text-gray-800'}`}>
      {label}
    </span>
  )
}
