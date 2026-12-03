import { useEffect, useState } from 'react'
import { UserPlus, Trash2, Search } from 'lucide-react'
import { api } from '../../api'
import { LoadingState, ErrorState, EmptyState } from '../Feedback'
import type { AdminEventSummary, AdminStaffAssignmentRecord, AdminUser } from '../../types/dashboards'

export default function AdminStaffAssignments() {
  const [assignments, setAssignments] = useState<AdminStaffAssignmentRecord[]>([])
  const [staffUsers, setStaffUsers] = useState<AdminUser[]>([])
  const [events, setEvents] = useState<AdminEventSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [actionMessage, setActionMessage] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')

  const [selectedUserId, setSelectedUserId] = useState<string>('')
  const [selectedEventId, setSelectedEventId] = useState<string>('')
  const [selectedRole, setSelectedRole] = useState<'gate_staff' | 'event_organizer'>('gate_staff')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    loadReferenceOptions()
  }, [])

  useEffect(() => {
    fetchAssignments()
  }, [search, statusFilter])

  const loadReferenceOptions = async () => {
    try {
      const [usersRes, eventsRes] = await Promise.all([
        api.adminUsers({ page_size: 100 }),
        api.adminAllEvents({ page_size: 100 }),
      ])
      const allUsers: AdminUser[] = usersRes.data.results || usersRes.data || []
      setStaffUsers(allUsers.filter((u) => u.role === 'staff' || u.role === 'admin'))
      const allEvents: AdminEventSummary[] = eventsRes.data.results || eventsRes.data || []
      setEvents(allEvents)
    } catch {
      // Non-fatal; assignments table can still load
    }
  }

  const fetchAssignments = async () => {
    try {
      setLoading(true)
      const params: Record<string, any> = {}
      if (statusFilter) params.status = statusFilter
      if (search.trim()) params.search = search.trim()

      const { data } = await api.adminStaffAssignments(params)
      setAssignments(Array.isArray(data) ? data : data.results || [])
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load staff assignments')
    } finally {
      setLoading(false)
    }
  }

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedUserId || !selectedEventId) return
    try {
      setSubmitting(true)
      setError(null)
      setActionMessage(null)
      await api.adminAssignStaff({
        user_id: Number(selectedUserId),
        event_id: Number(selectedEventId),
        role: selectedRole,
      })
      setActionMessage('Staff member assigned to event.')
      setSelectedUserId('')
      setSelectedEventId('')
      await fetchAssignments()
    } catch (err: any) {
      setError(
        err.response?.data?.error ||
          err.response?.data?.message ||
          err.message ||
          'Failed to assign staff',
      )
    } finally {
      setSubmitting(false)
    }
  }

  const handleRevoke = async (assignmentId: number) => {
    try {
      setError(null)
      setActionMessage(null)
      await api.adminRevokeStaffAssignment(assignmentId)
      setActionMessage('Staff assignment revoked.')
      await fetchAssignments()
    } catch (err: any) {
      setError(err.response?.data?.message || err.message || 'Failed to revoke assignment')
    }
  }

  return (
    <div className="space-y-6">
      {/* Assign Staff Form */}
      <form onSubmit={handleAssign} className="bg-white rounded-lg shadow p-6 space-y-4">
        <div className="flex items-center gap-2">
          <UserPlus className="w-5 h-5 text-blue-600" />
          <h2 className="text-lg font-semibold text-gray-900">Assign Staff to Event</h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <select
            aria-label="Select staff user"
            value={selectedUserId}
            onChange={(e) => setSelectedUserId(e.target.value)}
            required
            className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
          >
            <option value="">Select staff / admin user...</option>
            {staffUsers.map((u) => (
              <option key={u.id} value={u.id}>
                {u.username} ({u.role})
              </option>
            ))}
          </select>

          <select
            aria-label="Select event"
            value={selectedEventId}
            onChange={(e) => setSelectedEventId(e.target.value)}
            required
            className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
          >
            <option value="">Select event...</option>
            {events.map((ev) => (
              <option key={ev.id} value={ev.id}>
                {ev.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Select assignment role"
            value={selectedRole}
            onChange={(e) => setSelectedRole(e.target.value as 'gate_staff' | 'event_organizer')}
            className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
          >
            <option value="gate_staff">Gate / Entry Staff</option>
            <option value="event_organizer">Event Organizer</option>
          </select>

          <button
            type="submit"
            disabled={submitting || !selectedUserId || !selectedEventId}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {submitting ? 'Assigning...' : 'Assign Staff'}
          </button>
        </div>
      </form>

      {actionMessage && (
        <div className="bg-green-50 border border-green-200 text-green-800 px-4 py-3 rounded-lg text-sm">
          {actionMessage}
        </div>
      )}
      {error && <ErrorState title="Error" message={error} />}

      {/* Filter Bar */}
      <div className="bg-white rounded-lg shadow p-4 flex flex-col md:flex-row gap-4 justify-between items-stretch md:items-center">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-2.5 w-5 h-5 text-gray-400" />
          <input
            type="text"
            placeholder="Search by staff email, username, or event..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div className="flex gap-2">
          {['', 'active', 'invited', 'revoked'].map((status) => (
            <button
              key={status || 'all'}
              onClick={() => setStatusFilter(status)}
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

      {/* Assignments Table */}
      {loading ? (
        <LoadingState label="Loading staff assignments" />
      ) : assignments.length === 0 ? (
        <EmptyState
          title="No staff assignments"
          description="No staff members are currently assigned to events."
        />
      ) : (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Staff</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Event</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Role</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Status</th>
                  <th className="px-6 py-3 text-left text-xs font-semibold text-gray-600 uppercase">Invited By</th>
                  <th className="px-6 py-3 text-right text-xs font-semibold text-gray-600 uppercase">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {assignments.map((a) => (
                  <tr key={a.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4 text-sm">
                      <p className="font-medium text-gray-900">{a.username || 'Pending invite'}</p>
                      <p className="text-xs text-gray-500">{a.email}</p>
                    </td>
                    <td className="px-6 py-4 text-sm font-medium text-gray-900">{a.event_name}</td>
                    <td className="px-6 py-4 text-sm text-gray-700">{a.role_display}</td>
                    <td className="px-6 py-4">
                      <span
                        className={`px-2.5 py-1 rounded-full text-xs font-semibold ${
                          a.status === 'active'
                            ? 'bg-green-100 text-green-800'
                            : a.status === 'invited'
                              ? 'bg-amber-100 text-amber-800'
                              : 'bg-red-100 text-red-800'
                        }`}
                      >
                        {a.status_display}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-sm text-gray-600">{a.invited_by || '—'}</td>
                    <td className="px-6 py-4 text-right">
                      {a.status !== 'revoked' && (
                        <button
                          onClick={() => handleRevoke(a.id)}
                          className="inline-flex items-center gap-1 px-3 py-1 bg-red-50 text-red-700 rounded-lg text-xs font-medium hover:bg-red-100"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                          Revoke
                        </button>
                      )}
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
