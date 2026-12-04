import { ArrowUpRight, CalendarDays, MapPin, Clock } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { EventRecord } from '../types'
import { formatDate, formatINR, formatTime } from '../utils/format'

function getEventStatus(startsAt: string): { label: string; variant: 'today' | 'soon' | 'upcoming' } | null {
  const now = new Date()
  const starts = new Date(startsAt)
  
  if (Number.isNaN(starts.getTime())) return null
  
  const diffMs = starts.getTime() - now.getTime()
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24))
  const diffHours = Math.floor(diffMs / (1000 * 60 * 60))
  
  // Event in the past
  if (diffMs < 0) return null
  
  // Today
  if (diffDays === 0) {
    if (diffHours < 3) return { label: 'Starting soon', variant: 'today' }
    return { label: 'Today', variant: 'today' }
  }
  
  // Tomorrow
  if (diffDays === 1) return { label: 'Tomorrow', variant: 'soon' }
  
  // This week (next 7 days)
  if (diffDays <= 7) return { label: 'This week', variant: 'soon' }
  
  // This month (8-30 days)
  if (diffDays <= 30) return { label: 'This month', variant: 'upcoming' }
  
  return null
}

export function EventCard({
  event,
  price,
}: {
  event: EventRecord
  price?: string | null
}) {
  const status = getEventStatus(event.starts_at)
  
  return (
    <article className="event-card">
      <Link
        className={`event-poster poster-tone-${event.id % 5}`}
        to={`/events/${event.id}`}
        aria-label={`View ${event.name}`}
      >
        <span className="poster-kicker">TICKETFLOW / LIVE</span>
        {status && (
          <span className={`event-status-badge event-status-${status.variant}`}>
            <Clock size={12} aria-hidden="true" />
            {status.label}
          </span>
        )}
        <span className="poster-mark" aria-hidden="true">{event.name.slice(0, 1)}</span>
        <span className="poster-date">{formatDate(event.starts_at)}</span>
      </Link>
      <div className="event-card-body">
        <div className="event-card-heading">
          <h3><Link to={`/events/${event.id}`}>{event.name}</Link></h3>
          <Link className="icon-link" to={`/events/${event.id}`} aria-label={`Details for ${event.name}`}>
            <ArrowUpRight size={17} />
          </Link>
        </div>
        <div className="event-meta">
          <CalendarDays size={15} aria-hidden="true" />
          <span>{formatDate(event.starts_at)} · {formatTime(event.starts_at)}</span>
        </div>
        <div className="event-meta">
          <MapPin size={15} aria-hidden="true" />
          <span>{event.venue_name}</span>
        </div>
        <div className="event-card-bottom">
          {price ? <span>from <strong>{formatINR(price)}</strong></span> : <span>Pricing TBA</span>}
          <Link to={`/events/${event.id}`} className="text-link">View event</Link>
        </div>
      </div>
    </article>
  )
}
