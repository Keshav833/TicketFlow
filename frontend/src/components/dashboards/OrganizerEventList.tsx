import { useState } from 'react'
import { Calendar, MapPin, AlertCircle, ArrowRight } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import type { OrganizerEvent } from '../../types/dashboards'

interface Props {
  events: OrganizerEvent[]
  onEventUpdate: () => void
}

type StatusFilter = 'all' | 'published' | 'draft' | 'completed' | 'cancelled'

const STATUS_TABS: Array<{ id: StatusFilter; label: string }> = [
  { id: 'all', label: 'All' },
  { id: 'published', label: 'Published' },
  { id: 'draft', label: 'Drafts' },
  { id: 'completed', label: 'Completed' },
  { id: 'cancelled', label: 'Cancelled' },
]

export default function OrganizerEventList({ events }: Props) {
  const navigate = useNavigate()
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all')

  const filteredEvents = events.filter((event) => {
    if (statusFilter === 'all') return true
    return event.status === statusFilter
  })

  if (events.length === 0) {
    return (
      <div className="bg-white rounded-lg shadow p-12 text-center">
        <AlertCircle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
        <p className="text-gray-600">No events yet. Create your first event to get started.</p>
      </div>
    )
  }

  return (
    <div>
      {/* Status Tabs */}
      <div className="flex gap-2 mb-6 border-b border-gray-200 overflow-x-auto">
        {STATUS_TABS.map(({ id, label }) => (
          <button
            key={id}
            onClick={() => setStatusFilter(id)}
            className={`px-4 py-2 font-medium text-sm border-b-2 transition-colors whitespace-nowrap ${
              statusFilter === id
                ? 'border-blue-600 text-blue-600'
                : 'border-transparent text-gray-600 hover:text-gray-900'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Event Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {filteredEvents.map((event) => (
          <EventCard key={event.id} event={event} onViewDetails={() => navigate(`/organizer/events/${event.id}`)} />
        ))}
      </div>

      {filteredEvents.length === 0 && (
        <div className="bg-white rounded-lg shadow p-12 text-center">
          <p className="text-gray-600">No {STATUS_TABS.find((t) => t.id === statusFilter)?.label.toLowerCase()} events</p>
        </div>
      )}
    </div>
  )
}

function EventCard({ event, onViewDetails }: { event: OrganizerEvent; onViewDetails: () => void }) {
  const capacity = event.total_seats || 0
  const available = event.available_seats || 0
  const sold = event.sold_seats || 0
  const held = event.held_seats || 0
  const occupancy = capacity > 0 ? Math.min(100, Math.round((sold / capacity) * 100)) : 0

  return (
    <div className="bg-white rounded-lg shadow hover:shadow-lg transition-shadow">
      {/* Header */}
      <div className={`px-6 py-4 border-b-4 ${statusBorderClass(event.status)}`}>
        <div className="flex items-start justify-between">
          <div className="flex-1">
            <h3 className="font-semibold text-gray-900 text-lg line-clamp-2">{event.name}</h3>
            <div className="flex items-center gap-2 mt-2 text-gray-600">
              <MapPin className="w-4 h-4" />
              <span className="text-sm">{event.venue?.name || 'Venue TBD'}</span>
            </div>
          </div>
          <StatusBadge status={event.status} />
        </div>
      </div>

      {/* Body */}
      <div className="px-6 py-4 space-y-4">
        {/* Date */}
        <div className="flex items-center gap-3 text-gray-700">
          <Calendar className="w-4 h-4 text-gray-400" />
          <div className="text-sm">
            <p>{new Date(event.starts_at).toLocaleDateString()}</p>
            <p className="text-gray-500">{new Date(event.starts_at).toLocaleTimeString()}</p>
          </div>
        </div>

        {/* Seat Status */}
        <div className="space-y-2">
          <div className="flex items-center justify-between text-sm">
            <span className="text-gray-600">Occupancy</span>
            <span className="font-semibold text-gray-900">{occupancy}%</span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-2">
            <div
              className="bg-blue-600 h-2 rounded-full transition-all"
              style={{ width: `${occupancy}%` }}
            ></div>
          </div>
        </div>

        {/* Stats */}
        <div className="grid grid-cols-3 gap-2 pt-2 border-t border-gray-200">
          <div className="text-center">
            <p className="text-lg font-bold text-green-600">{available}</p>
            <p className="text-xs text-gray-600">Available</p>
          </div>
          <div className="text-center">
            <p className="text-lg font-bold text-blue-600">{held}</p>
            <p className="text-xs text-gray-600">Held</p>
          </div>
          <div className="text-center">
            <p className="text-lg font-bold text-purple-600">{sold}</p>
            <p className="text-xs text-gray-600">Sold</p>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="px-6 py-4 bg-gray-50 rounded-b-lg border-t border-gray-200">
        <button
          onClick={onViewDetails}
          className="w-full px-4 py-2 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 transition-colors flex items-center justify-center gap-2"
        >
          View Details
          <ArrowRight size={16} />
        </button>
      </div>
    </div>
  )
}

function statusBorderClass(status: string): string {
  switch (status) {
    case 'published':
      return 'border-green-500'
    case 'cancelled':
    case 'rejected':
      return 'border-red-500'
    case 'completed':
      return 'border-blue-500'
    case 'pending_review':
      return 'border-orange-500'
    default:
      return 'border-yellow-500'
  }
}

function StatusBadge({ status }: { status: string }) {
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
