import { Calendar, MapPin, TrendingUp, AlertCircle } from 'lucide-react'
import type { OrganizerEvent } from '../../types/dashboards'

interface Props {
  events: OrganizerEvent[]
  onEventUpdate: () => void
}

export default function OrganizerEventList({ events }: Props) {
  if (events.length === 0) {
    return (
      <div className="bg-white rounded-lg shadow p-12 text-center">
        <AlertCircle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
        <p className="text-gray-600">No events yet. Create your first event to get started.</p>
      </div>
    )
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      {events.map((event) => (
        <EventCard key={event.id} event={event} />
      ))}
    </div>
  )
}

function EventCard({ event }: { event: OrganizerEvent }) {
  const isUpcoming = new Date(event.starts_at) > new Date()
  const capacity = event.total_seats
  const available = event.available_seats
  const sold = event.sold_seats
  const occupancy = Math.round((sold / capacity) * 100)

  return (
    <div className="bg-white rounded-lg shadow hover:shadow-lg transition-shadow">
      {/* Header */}
      <div className={`px-6 py-4 border-b-4 ${
        event.status === 'published' ? 'border-green-500' :
        event.status === 'cancelled' ? 'border-red-500' :
        'border-yellow-500'
      }`}>
        <div className="flex items-start justify-between">
          <div className="flex-1">
            <h3 className="font-semibold text-gray-900 text-lg line-clamp-2">{event.name}</h3>
            <div className="flex items-center gap-2 mt-2 text-gray-600">
              <MapPin className="w-4 h-4" />
              <span className="text-sm">{event.venue_name}</span>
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
            <p className="text-lg font-bold text-blue-600">{event.held_seats}</p>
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
        <button className="w-full px-4 py-2 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 transition-colors">
          View Details
        </button>
      </div>
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    draft: 'bg-yellow-100 text-yellow-800',
    published: 'bg-green-100 text-green-800',
    cancelled: 'bg-red-100 text-red-800',
  }

  return (
    <span className={`px-3 py-1 rounded-full text-xs font-semibold whitespace-nowrap ${colors[status] || colors.draft}`}>
      {status}
    </span>
  )
}
