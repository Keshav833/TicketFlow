import { ArrowRight, CalendarDays, Clock3, MapPin, TicketCheck, IndianRupee } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import { getApiErrorMessage } from '../api/client'
import { ErrorState, LoadingState } from '../components/Feedback'
import type { EventRecord, Venue, EventSeat } from '../types'
import { formatDate, formatTime, formatINR } from '../utils/format'

interface TierSummary {
  name: string
  minPrice: number
  maxPrice: number
  availableCount: number
}

export function EventDetailsPage() {
  const { eventId = '' } = useParams()
  const id = Number(eventId)
  const [event, setEvent] = useState<EventRecord | null>(null)
  const [venue, setVenue] = useState<Venue | null>(null)
  const [tiers, setTiers] = useState<TierSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = () => {
    if (!Number.isInteger(id) || id < 1) {
      setLoading(false)
      setError('This event could not be found.')
      return
    }
    setLoading(true)
    setError('')
    
    Promise.all([
      api.event(id),
      api.eventSeats(id, 1)
    ])
      .then(async ([eventResponse, seatsResponse]) => {
        setEvent(eventResponse.data)
        
        // Build tier summary from first page of seats
        const tierMap = new Map<string, TierSummary>()
        seatsResponse.data.results.forEach((seat: EventSeat) => {
          const existing = tierMap.get(seat.ticket_tier_name)
          const price = Number(seat.price)
          const isAvailable = seat.availability_status === 'available'
          
          if (existing) {
            existing.minPrice = Math.min(existing.minPrice, price)
            existing.maxPrice = Math.max(existing.maxPrice, price)
            if (isAvailable) existing.availableCount++
          } else {
            tierMap.set(seat.ticket_tier_name, {
              name: seat.ticket_tier_name,
              minPrice: price,
              maxPrice: price,
              availableCount: isAvailable ? 1 : 0
            })
          }
        })
        setTiers(Array.from(tierMap.values()).sort((a, b) => a.minPrice - b.minPrice))
        
        const venueId = eventResponse.data.venue_id
        if (typeof venueId !== 'number' || !Number.isInteger(venueId) || venueId < 1) {
          setVenue(null)
          return
        }
        const venueResponse = await api.venue(venueId)
        setVenue(venueResponse.data)
      })
      .catch((cause: unknown) => setError(getApiErrorMessage(cause)))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    load()
  }, [id])

  if (loading) return <div className="content-wrap page-section"><LoadingState label="Loading event" /></div>
  if (error || !event) {
    return <div className="content-wrap page-section"><ErrorState message={error || 'This event could not be found.'} onRetry={load} /></div>
  }

  const lowestPrice = tiers.length > 0 ? tiers[0].minPrice : null

  return (
    <div className="content-wrap page-section">
      <div className={`event-detail-banner poster-tone-${event.id % 5}`}>
        <span className="banner-kicker">TICKETFLOW PRESENTS</span>
        <span className="banner-glyph" aria-hidden="true">{event.name.slice(0, 1)}</span>
        <span className="banner-bottom">MAKE THE MOMENT YOURS</span>
      </div>
      <div className="event-detail-grid">
        <article className="event-detail-main">
          <p className="eyebrow">THE EXPERIENCE</p>
          <h1>{event.name}</h1>
          <div className="detail-meta-list">
            <div><CalendarDays size={18} /><span><strong>{formatDate(event.starts_at)}</strong><small>Event date</small></span></div>
            <div><Clock3 size={18} /><span><strong>{formatTime(event.starts_at)} – {formatTime(event.ends_at)}</strong><small>Local event time</small></span></div>
            <div><MapPin size={18} /><span><strong>{venue?.name || event.venue_name}</strong><small>{venue ? `${venue.city} · ${venue.address}` : 'Venue details'}</small></span></div>
          </div>
          
          {tiers.length > 0 && (
            <section className="ticket-tiers-section">
              <h2>Ticket tiers & pricing</h2>
              <div className="tier-cards">
                {tiers.map((tier, index) => (
                  <div key={tier.name} className="tier-card">
                    <div className="tier-card-header">
                      <div className={`tier-badge tier-badge-${index % 3}`}>{tier.name}</div>
                      {tier.availableCount > 0 ? (
                        <span className="tier-availability">{tier.availableCount}+ available</span>
                      ) : (
                        <span className="tier-unavailable">Limited</span>
                      )}
                    </div>
                    <div className="tier-price">
                      {tier.minPrice === tier.maxPrice ? (
                        <strong>{formatINR(tier.minPrice)}</strong>
                      ) : (
                        <strong>{formatINR(tier.minPrice)} – {formatINR(tier.maxPrice)}</strong>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}
          
          <section className="description-section">
            <h2>About this event</h2>
            <p>{event.description || 'More details about this event will be shared soon. Save your seat and get ready for a memorable experience.'}</p>
          </section>
          <div className="booking-guidance">
            <TicketCheck size={19} />
            <p>Select your available seats in the next step. A seat hold is created only when you confirm your selection.</p>
          </div>
        </article>
        <aside className="booking-summary-card">
          <p className="eyebrow">YOUR NIGHT OUT</p>
          <h2>Be there for it.</h2>
          {lowestPrice !== null && (
            <p className="starting-price">
              Tickets from <strong>{formatINR(lowestPrice)}</strong>
            </p>
          )}
          <p className="starting-price">See live seat availability and ticket prices before you book.</p>
          <div className="summary-rule" />
          <p className="summary-note">Available seats and current pricing are confirmed by TicketFlow before booking.</p>
          <Link className="button button-primary button-full" to={`/events/${event.id}/seats`}>
            Choose seats <ArrowRight size={17} />
          </Link>
          <p className="secure-note">Secure payment handled by Razorpay</p>
        </aside>
      </div>
    </div>
  )
}
