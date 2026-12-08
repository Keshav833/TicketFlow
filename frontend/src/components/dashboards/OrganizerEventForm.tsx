import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { ErrorState } from '../Feedback'
import {
  AlertCircle,
  Calendar,
  MapPin,
  FileText,
  Building2,
  Plus,
  Trash2,
  Ticket,
  CheckCircle2,
  ChevronRight,
  ChevronLeft,
} from 'lucide-react'
import { api } from '../../api'
import type { Venue, VenueSpace, VenueSeat } from '../../types'

interface Props {
  onEventCreated: () => void
}

type EventType = 'single_session' | 'multi_session' | 'multiple_showtimes'

interface DefaultTier {
  id: string
  name: string
  price: string
}

interface SessionDraft {
  id: string
  space_id: number | ''
  starts_at: string
  ends_at: string
  seating_mode: 'reserved'
  // Map of tier.id -> { priceOverride?: string, seat_ids: number[] }
  tierAllocations: Record<string, { priceOverride?: string; seat_ids: number[] }>
}

const STEPS = [
  'Event Details',
  'Schedule',
  'Venue',
  'Ticket Tiers',
  'Seat Allocation',
  'Review & Publish',
]

function createId() {
  return Math.random().toString(36).slice(2, 10)
}

function toIsoWithOffset(localDateTime: string): string {
  if (!localDateTime) return ''
  const date = new Date(localDateTime)
  if (Number.isNaN(date.getTime())) return localDateTime
  return date.toISOString()
}

const TIER_COLORS = [
  'bg-indigo-600 text-white border-indigo-600',
  'bg-amber-500 text-white border-amber-500',
  'bg-cyan-600 text-white border-cyan-600',
  'bg-emerald-600 text-white border-emerald-600',
  'bg-rose-600 text-white border-rose-600',
  'bg-purple-600 text-white border-purple-600',
]

function getTierColorClass(tierIndex: number): string {
  return TIER_COLORS[tierIndex % TIER_COLORS.length]
}

function groupSeatsByRow(seats: VenueSeat[]): Array<[string, VenueSeat[]]> {
  const map = new Map<string, VenueSeat[]>()
  for (const seat of seats) {
    const rowList = map.get(seat.row) || []
    rowList.push(seat)
    map.set(seat.row, rowList)
  }
  const entries = Array.from(map.entries()).sort(([a], [b]) =>
    a.length !== b.length ? a.length - b.length : a.localeCompare(b)
  )
  for (const [, rowSeats] of entries) {
    rowSeats.sort((a, b) => a.number - b.number)
  }
  return entries
}

export default function OrganizerEventForm({ onEventCreated }: Props) {
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [venues, setVenues] = useState<Venue[]>([])
  const [loadingVenues, setLoadingVenues] = useState(true)
  const [selectedVenueId, setSelectedVenueId] = useState<number | ''>('')

  const [spaces, setSpaces] = useState<VenueSpace[]>([])
  const [loadingSpaces, setLoadingSpaces] = useState(false)

  const [seatsBySpace, setSeatsBySpace] = useState<Record<number, VenueSeat[]>>({})
  const [loadingSeatsBySpace, setLoadingSeatsBySpace] = useState<Record<number, boolean>>({})
  const [availabilityBySession, setAvailabilityBySession] = useState<
    Record<
      string,
      Record<
        number,
        {
          is_available: boolean
          conflicts: Array<{ event_name: string; starts_at: string; ends_at: string }>
        }
      >
    >
  >({})

  const [eventType, setEventType] = useState<EventType>('single_session')
  const [eventData, setEventData] = useState({
    name: '',
    description: '',
  })

  const [tiers, setTiers] = useState<DefaultTier[]>([
    { id: createId(), name: 'Standard', price: '500.00' },
  ])

  const [sessions, setSessions] = useState<SessionDraft[]>([
    {
      id: createId(),
      space_id: '',
      starts_at: '',
      ends_at: '',
      seating_mode: 'reserved',
      tierAllocations: {},
    },
  ])

  useEffect(() => {
    const fetchVenues = async () => {
      try {
        setLoadingVenues(true)
        const response = await api.listVenues()
        setVenues(response.data.results || [])
      } catch {
        setError('Failed to load venues. Please refresh and try again.')
      } finally {
        setLoadingVenues(false)
      }
    }
    fetchVenues()
  }, [])

  useEffect(() => {
    if (!selectedVenueId) {
      setSpaces([])
      return
    }
    const fetchSpaces = async () => {
      try {
        setLoadingSpaces(true)
        const response = await api.listVenueSpaces(Number(selectedVenueId))
        const data = Array.isArray(response.data)
          ? response.data
          : response.data.results || []
        setSpaces(data)
      } catch {
        setSpaces([])
      } finally {
        setLoadingSpaces(false)
      }
    }
    fetchSpaces()
  }, [selectedVenueId])

  useEffect(() => {
    if (!selectedVenueId) {
      setAvailabilityBySession({})
      return
    }
    const checkAll = async () => {
      const next: typeof availabilityBySession = {}
      await Promise.all(
        sessions.map(async (s) => {
          if (!s.starts_at || !s.ends_at) return
          try {
            const { data } = await api.checkVenueSpaceAvailability(
              Number(selectedVenueId),
              toIsoWithOffset(s.starts_at),
              toIsoWithOffset(s.ends_at)
            )
            const map: Record<number, { is_available: boolean; conflicts: any[] }> = {}
            for (const item of data) {
              map[item.id] = { is_available: item.is_available, conflicts: item.conflicts }
            }
            next[s.id] = map
          } catch {
            // Ignore transient availability check errors
          }
        })
      )
      setAvailabilityBySession(next)
    }
    checkAll()
  }, [selectedVenueId, sessions.map((s) => `${s.starts_at}|${s.ends_at}`).join(',')])

  const loadSeatsForSpace = async (venueId: number, spaceId: number) => {
    if (seatsBySpace[spaceId]) return
    try {
      setLoadingSeatsBySpace((prev) => ({ ...prev, [spaceId]: true }))
      const response = await api.listVenueSeats(venueId, spaceId)
      const data = Array.isArray(response.data)
        ? response.data
        : response.data.results || []
      setSeatsBySpace((prev) => ({ ...prev, [spaceId]: data }))

      // Auto-populate tiers and allocations from permanent venue seat categories
      if (data.length > 0) {
        const grouped = new Map<string, number[]>()
        for (const seat of data) {
          const cat = seat.category || 'Standard'
          const list = grouped.get(cat) || []
          list.push(seat.id)
          grouped.set(cat, list)
        }
        const newTiers: DefaultTier[] = Array.from(grouped.keys()).map((cat) => ({
          id: createId(),
          name: cat,
          price: cat.toLowerCase() === 'vip' ? '1500.00' : '500.00',
        }))
        setTiers(newTiers)
        setSessions((prev) =>
          prev.map((s) => {
            if (Number(s.space_id) !== spaceId) return s
            const alloc: SessionDraft['tierAllocations'] = {}
            newTiers.forEach((t) => {
              alloc[t.id] = { seat_ids: grouped.get(t.name) || [] }
            })
            return { ...s, tierAllocations: alloc }
          })
        )
      }
    } catch {
      setSeatsBySpace((prev) => ({ ...prev, [spaceId]: [] }))
    } finally {
      setLoadingSeatsBySpace((prev) => ({ ...prev, [spaceId]: false }))
    }
  }

  const handleEventTypeChange = (type: EventType) => {
    setEventType(type)
    if (type === 'single_session' && sessions.length > 1) {
      setSessions([sessions[0]])
    }
  }

  const handleVenueChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const val = e.target.value ? Number(e.target.value) : ''
    setSelectedVenueId(val)
    setError(null)
    setSessions((prev) =>
      prev.map((s) => ({
        ...s,
        space_id: '',
        tierAllocations: {},
      }))
    )
  }

  const addSession = () => {
    setSessions((prev) => [
      ...prev,
      {
        id: createId(),
        space_id: prev[0]?.space_id || '',
        starts_at: '',
        ends_at: '',
        seating_mode: 'reserved',
        tierAllocations: {},
      },
    ])
  }

  const removeSession = (sessionId: string) => {
    if (sessions.length <= 1) return
    setSessions((prev) => prev.filter((s) => s.id !== sessionId))
  }

  const updateSession = (sessionId: string, patch: Partial<SessionDraft>) => {
    setSessions((prev) =>
      prev.map((s) => {
        if (s.id !== sessionId) return s
        const updated = { ...s, ...patch }
        if (patch.space_id !== undefined && patch.space_id !== s.space_id) {
          updated.tierAllocations = {}
          if (patch.space_id && selectedVenueId) {
            loadSeatsForSpace(Number(selectedVenueId), Number(patch.space_id))
          }
        }
        return updated
      })
    )
  }

  const addTier = () => {
    setTiers((prev) => [...prev, { id: createId(), name: '', price: '0.00' }])
  }

  const removeTier = (tierId: string) => {
    if (tiers.length <= 1) return
    setTiers((prev) => prev.filter((t) => t.id !== tierId))
  }

  const updateTier = (tierId: string, patch: Partial<DefaultTier>) => {
    setTiers((prev) => prev.map((t) => (t.id === tierId ? { ...t, ...patch } : t)))
  }

  const setTierPriceOverride = (sessionId: string, tierId: string, price: string) => {
    setSessions((prev) =>
      prev.map((s) => {
        if (s.id !== sessionId) return s
        const cur = s.tierAllocations[tierId] || { seat_ids: [] }
        return {
          ...s,
          tierAllocations: {
            ...s.tierAllocations,
            [tierId]: { ...cur, priceOverride: price },
          },
        }
      })
    )
  }

  const toggleSeatForTier = (sessionId: string, tierId: string, seatId: number) => {
    setSessions((prev) =>
      prev.map((s) => {
        if (s.id !== sessionId) return s
        const nextAlloc: SessionDraft['tierAllocations'] = {}
        for (const t of tiers) {
          const cur = s.tierAllocations[t.id] || { seat_ids: [] }
          if (t.id === tierId) {
            const exists = cur.seat_ids.includes(seatId)
            nextAlloc[t.id] = {
              ...cur,
              seat_ids: exists
                ? cur.seat_ids.filter((id) => id !== seatId)
                : [...cur.seat_ids, seatId],
            }
          } else {
            nextAlloc[t.id] = {
              ...cur,
              seat_ids: cur.seat_ids.filter((id) => id !== seatId),
            }
          }
        }
        return { ...s, tierAllocations: nextAlloc }
      })
    )
  }

  const setTierSeatIds = (sessionId: string, tierId: string, seatIds: number[]) => {
    setSessions((prev) =>
      prev.map((s) => {
        if (s.id !== sessionId) return s
        const cur = s.tierAllocations[tierId] || { seat_ids: [] }
        return {
          ...s,
          tierAllocations: {
            ...s.tierAllocations,
            [tierId]: { ...cur, seat_ids: seatIds },
          },
        }
      })
    )
  }

  const validateStep = (targetStep: number): boolean => {
    setError(null)
    if (targetStep > 0 && !eventData.name.trim()) {
      setError('Please enter an event name.')
      return false
    }
    if (targetStep > 1) {
      for (let i = 0; i < sessions.length; i++) {
        const s = sessions[i]
        if (!s.starts_at || !s.ends_at) {
          setError(`Session ${i + 1}: Please provide start and end times.`)
          return false
        }
        if (new Date(s.ends_at) <= new Date(s.starts_at)) {
          setError(`Session ${i + 1}: End time must be after start time.`)
          return false
        }
      }
    }
    if (targetStep > 2) {
      if (!selectedVenueId) {
        setError('Please select a venue.')
        return false
      }
      for (let i = 0; i < sessions.length; i++) {
        if (!sessions[i].space_id) {
          setError(`Session ${i + 1}: Please select a venue space.`)
          return false
        }
      }
    }
    if (targetStep > 3) {
      for (const t of tiers) {
        if (!t.name.trim()) {
          setError('Every ticket tier must have a name.')
          return false
        }
      }
    }
    if (targetStep > 4) {
      for (let i = 0; i < sessions.length; i++) {
        const s = sessions[i]
        const totalAssigned = tiers.reduce(
          (sum, t) => sum + (s.tierAllocations[t.id]?.seat_ids.length || 0),
          0
        )
        if (totalAssigned === 0) {
          setError(`Session ${i + 1}: Please assign at least one physical seat.`)
          return false
        }
      }
    }
    return true
  }

  const handleSubmit = async (publishStatus: 'draft' | 'published') => {
    if (!validateStep(5)) return
    try {
      setLoading(true)
      setError(null)
      const payload = {
        name: eventData.name.trim(),
        description: eventData.description,
        venue_id: Number(selectedVenueId),
        status: publishStatus,
        sessions: sessions.map((s) => ({
          space_id: Number(s.space_id),
          starts_at: toIsoWithOffset(s.starts_at),
          ends_at: toIsoWithOffset(s.ends_at),
          seating_mode: s.seating_mode,
          ticket_tiers: tiers
            .filter((t) => (s.tierAllocations[t.id]?.seat_ids.length || 0) > 0)
            .map((t) => {
              const alloc = s.tierAllocations[t.id]
              return {
                name: t.name.trim(),
                price: alloc?.priceOverride?.trim() ? alloc.priceOverride : t.price,
                seat_ids: alloc.seat_ids,
              }
            }),
        })),
      }

      await api.createOrganizerEvent(payload)
      onEventCreated()
      navigate('/organizer')
    } catch (err: any) {
      const responseData = err?.response?.data
      if (responseData && typeof responseData === 'object') {
        const messages = Object.entries(responseData).map(([k, v]) => {
          const arr = Array.isArray(v) ? v.map(String) : [String(v)]
          return `${k}: ${arr.join(', ')}`
        })
        setError(messages.join(' | ') || 'Failed to create event.')
      } else {
        setError('Failed to create event. Please check your inputs and try again.')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      {/* Stepper */}
      <div className="flex flex-wrap items-center gap-2 bg-white p-3 rounded-xl border border-gray-200">
        {STEPS.map((label, idx) => (
          <button
            key={label}
            type="button"
            onClick={() => {
              if (idx < step || validateStep(idx)) setStep(idx)
            }}
            className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${
              idx === step
                ? 'bg-indigo-600 text-white'
                : idx < step
                ? 'bg-indigo-50 text-indigo-700'
                : 'text-gray-500 hover:bg-gray-100'
            }`}
          >
            {idx + 1}. {label}
          </button>
        ))}
      </div>

      {error && <ErrorState title="Validation Error" message={error} />}

      {/* STEP 1: EVENT DETAILS */}
      {step === 0 && (
        <div className="bg-white rounded-xl border border-gray-200 p-6 space-y-4">
          <div className="flex items-center gap-2 text-lg font-semibold text-gray-900">
            <FileText className="w-5 h-5 text-indigo-600" />
            <h2>Step 1: Event Details</h2>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Event Type *
            </label>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {(
                [
                  { id: 'single_session', title: 'Single Session', desc: 'One-time workshop or event' },
                  { id: 'multi_session', title: 'Multi-Day / Multi-Session', desc: 'Conferences & festivals' },
                  { id: 'multiple_showtimes', title: 'Multiple Showtimes', desc: 'Cinema & repeated shows' },
                ] as const
              ).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => handleEventTypeChange(opt.id)}
                  className={`p-3 text-left rounded-lg border transition-colors ${
                    eventType === opt.id
                      ? 'border-indigo-600 bg-indigo-50'
                      : 'border-gray-200 hover:border-gray-300'
                  }`}
                >
                  <div className="text-sm font-semibold text-gray-900">{opt.title}</div>
                  <div className="text-xs text-gray-500 mt-0.5">{opt.desc}</div>
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Event Name *
            </label>
            <input
              type="text"
              value={eventData.name}
              onChange={(e) => setEventData({ ...eventData, name: e.target.value })}
              placeholder="e.g., Technology Conference 2026"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Description
            </label>
            <textarea
              rows={3}
              value={eventData.description}
              onChange={(e) => setEventData({ ...eventData, description: e.target.value })}
              placeholder="Describe your event..."
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
            />
          </div>
        </div>
      )}

      {/* STEP 2: SCHEDULE */}
      {step === 1 && (
        <div className="bg-white rounded-xl border border-gray-200 p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-lg font-semibold text-gray-900">
              <Calendar className="w-5 h-5 text-indigo-600" />
              <h2>Step 2: Schedule</h2>
            </div>
            {eventType !== 'single_session' && (
              <button
                type="button"
                onClick={addSession}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium text-indigo-600 bg-indigo-50 rounded-lg hover:bg-indigo-100"
              >
                <Plus className="w-4 h-4" />
                Add {eventType === 'multiple_showtimes' ? 'Showtime' : 'Session'}
              </button>
            )}
          </div>
          <p className="text-xs text-gray-500">
            Overall event start and end dates are automatically calculated from your sessions.
          </p>

          {sessions.map((session, idx) => (
            <div key={session.id} className="p-4 border border-gray-200 rounded-lg space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-gray-800">
                  {eventType === 'multiple_showtimes' ? `Showtime ${idx + 1}` : `Session ${idx + 1}`}
                </span>
                {sessions.length > 1 && (
                  <button
                    type="button"
                    onClick={() => removeSession(session.id)}
                    className="text-xs text-red-600 hover:underline inline-flex items-center gap-1"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    Remove
                  </button>
                )}
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-gray-700 mb-1">Starts At *</label>
                  <input
                    type="datetime-local"
                    value={session.starts_at}
                    onChange={(e) => updateSession(session.id, { starts_at: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-700 mb-1">Ends At *</label>
                  <input
                    type="datetime-local"
                    value={session.ends_at}
                    onChange={(e) => updateSession(session.id, { ends_at: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg"
                  />
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* STEP 3: VENUE */}
      {step === 2 && (
        <div className="bg-white rounded-xl border border-gray-200 p-6 space-y-4">
          <div className="flex items-center gap-2 text-lg font-semibold text-gray-900">
            <Building2 className="w-5 h-5 text-indigo-600" />
            <h2>Step 3: Venue & Spaces</h2>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              <MapPin className="w-4 h-4 inline mr-1" />
              Select Venue *
            </label>
            <select
              value={selectedVenueId}
              onChange={handleVenueChange}
              disabled={loadingVenues}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg"
            >
              <option value="">{loadingVenues ? 'Loading venues...' : '-- Select a venue --'}</option>
              {venues.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.name} ({v.city}) — {v.space_count ?? 0} spaces, {v.seat_count ?? 0} seats
                </option>
              ))}
            </select>
          </div>

          {sessions.map((session, idx) => (
            <div key={session.id} className="p-4 border border-gray-200 rounded-lg grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">
                  Session {idx + 1} Venue Space *
                </label>
                <select
                  value={session.space_id}
                  disabled={!selectedVenueId || loadingSpaces}
                  onChange={(e) =>
                    updateSession(session.id, {
                      space_id: e.target.value ? Number(e.target.value) : '',
                    })
                  }
                  className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg"
                >
                  <option value="">
                    {!selectedVenueId
                      ? 'Select a venue first'
                      : loadingSpaces
                      ? 'Loading spaces...'
                      : '-- Select a space --'}
                  </option>
                  {spaces.map((sp) => {
                    const avail = availabilityBySession[session.id]?.[sp.id]
                    const statusLabel = avail
                      ? avail.is_available
                        ? 'Available'
                        : `Unavailable (${avail.conflicts[0]?.event_name || 'Conflict'})`
                      : `Capacity: ${sp.capacity}`
                    return (
                      <option
                        key={sp.id}
                        value={sp.id}
                        disabled={avail ? !avail.is_available : false}
                      >
                        {sp.name} — {statusLabel}
                      </option>
                    )
                  })}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Seating Mode</label>
                <select
                  value={session.seating_mode}
                  onChange={() => {}}
                  className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg bg-white"
                >
                  <option value="reserved">Reserved Seating</option>
                  <option value="general_admission" disabled>
                    General Admission (Unavailable)
                  </option>
                </select>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* STEP 4: TICKET TIERS */}
      {step === 3 && (
        <div className="bg-white rounded-xl border border-gray-200 p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-lg font-semibold text-gray-900">
              <Ticket className="w-5 h-5 text-indigo-600" />
              <h2>Step 4: Ticket Tiers & Pricing</h2>
            </div>
            <button
              type="button"
              onClick={addTier}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium text-indigo-600 bg-indigo-50 rounded-lg hover:bg-indigo-100"
            >
              <Plus className="w-4 h-4" />
              Add Tier
            </button>
          </div>

          {tiers.map((tier, idx) => (
            <div key={tier.id} className="p-4 border border-gray-200 rounded-lg grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">
                  Tier {idx + 1} Name *
                </label>
                <input
                  type="text"
                  value={tier.name}
                  onChange={(e) => updateTier(tier.id, { name: e.target.value })}
                  placeholder="e.g., VIP, Standard, Silver"
                  className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Default Price *</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={tier.price}
                  onChange={(e) => updateTier(tier.id, { price: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg"
                />
              </div>
              <div className="flex justify-end">
                {tiers.length > 1 && (
                  <button
                    type="button"
                    onClick={() => removeTier(tier.id)}
                    className="text-xs text-red-600 hover:underline"
                  >
                    Remove Tier
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* STEP 5: SEAT ALLOCATION */}
      {step === 4 && (
        <div className="space-y-6">
          {sessions.map((session, sIdx) => {
            const spaceIdNum = session.space_id ? Number(session.space_id) : null
            const spaceSeats = spaceIdNum ? seatsBySpace[spaceIdNum] || [] : []
            const isLoadingSeats = spaceIdNum ? loadingSeatsBySpace[spaceIdNum] : false

            const assignedElsewhereMap = new Map<number, string>()
            tiers.forEach((t) => {
              const ids = session.tierAllocations[t.id]?.seat_ids || []
              ids.forEach((seatId) => assignedElsewhereMap.set(seatId, t.id))
            })

            return (
              <div key={session.id} className="bg-white rounded-xl border border-gray-200 p-6 space-y-4">
                <h3 className="font-semibold text-gray-900">
                  Session {sIdx + 1} Seat Allocation ({spaceSeats.length} physical seats)
                </h3>

                {spaceIdNum && !isLoadingSeats && spaceSeats.length === 0 && (
                  <div className="flex items-start gap-2 p-3 bg-amber-50 border border-amber-200 rounded-lg text-sm text-amber-800">
                    <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
                    <span>
                      This venue space has no physical seats configured. Please generate seats in My Venues first.
                    </span>
                  </div>
                )}

                {tiers.map((tier, tIdx) => {
                  const alloc = session.tierAllocations[tier.id] || { seat_ids: [] }
                  return (
                    <div key={tier.id} className="border border-gray-200 rounded-lg p-4 space-y-3 bg-gray-50/50">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex items-center gap-2">
                          <span className={`w-3 h-3 rounded-full ${getTierColorClass(tIdx).split(' ')[0]}`} />
                          <span className="font-semibold text-sm text-gray-900">{tier.name}</span>
                          <span className="text-xs text-gray-500">
                            ({alloc.seat_ids.length} seat(s) selected)
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          {sessions.length > 1 && (
                            <input
                              type="number"
                              step="0.01"
                              min="0"
                              placeholder={`Override (${tier.price})`}
                              value={alloc.priceOverride || ''}
                              onChange={(e) => setTierPriceOverride(session.id, tier.id, e.target.value)}
                              className="w-36 px-2 py-1 text-xs border border-gray-300 rounded bg-white"
                            />
                          )}
                          <input
                            type="number"
                            min="0"
                            max={spaceSeats.length}
                            placeholder="Count"
                            className="w-20 px-2 py-1 text-xs border border-gray-300 rounded bg-white"
                            onChange={(e) => {
                              const count = Number(e.target.value)
                              if (!Number.isNaN(count) && count >= 0) {
                                const assignedElsewhere = new Set(
                                  tiers
                                    .filter((t) => t.id !== tier.id)
                                    .flatMap((t) => session.tierAllocations[t.id]?.seat_ids || [])
                                )
                                const availableIds = spaceSeats
                                  .filter((seat) => !assignedElsewhere.has(seat.id))
                                  .slice(0, count)
                                  .map((seat) => seat.id)
                                setTierSeatIds(session.id, tier.id, availableIds)
                              }
                            }}
                          />
                          <button
                            type="button"
                            onClick={() => {
                              const assignedElsewhere = new Set(
                                tiers
                                  .filter((t) => t.id !== tier.id)
                                  .flatMap((t) => session.tierAllocations[t.id]?.seat_ids || [])
                              )
                              const availableIds = spaceSeats
                                .filter((seat) => !assignedElsewhere.has(seat.id))
                                .map((seat) => seat.id)
                              setTierSeatIds(session.id, tier.id, availableIds)
                            }}
                            className="text-xs font-medium text-indigo-600 hover:underline"
                          >
                            Select All Unassigned
                          </button>
                        </div>
                      </div>

                      {spaceIdNum && spaceSeats.length > 0 && (
                        <div className="p-3 bg-white border border-gray-200 rounded-lg space-y-3">
                          <div className="w-full py-1.5 text-center text-xs font-semibold tracking-widest uppercase text-gray-500 bg-gray-100 rounded border border-gray-200">
                            Stage / Screen
                          </div>
                          <div className="overflow-x-auto pb-1">
                            <div className="inline-block min-w-full space-y-1.5">
                              {groupSeatsByRow(spaceSeats).map(([rowLabel, rowSeats]) => (
                                <div key={rowLabel} className="flex items-center gap-2">
                                  <span className="w-6 text-xs font-bold text-gray-500 text-right shrink-0">
                                    {rowLabel}
                                  </span>
                                  <div className="flex items-center gap-1.5 flex-nowrap">
                                    {rowSeats.map((seat) => {
                                      const ownerTierId = assignedElsewhereMap.get(seat.id)
                                      const ownerTierIdx = ownerTierId
                                        ? tiers.findIndex((t) => t.id === ownerTierId)
                                        : -1
                                      const isSelectedHere = ownerTierId === tier.id
                                      const isAssignedElsewhere = Boolean(
                                        ownerTierId && ownerTierId !== tier.id
                                      )
                                      return (
                                        <button
                                          key={seat.id}
                                          type="button"
                                          disabled={isAssignedElsewhere}
                                          onClick={() => toggleSeatForTier(session.id, tier.id, seat.id)}
                                          className={`min-w-[2.25rem] px-1.5 py-1 text-xs font-medium rounded border transition-colors shrink-0 ${
                                            isSelectedHere
                                              ? getTierColorClass(tIdx)
                                              : isAssignedElsewhere
                                              ? `${getTierColorClass(ownerTierIdx)} opacity-45 cursor-not-allowed`
                                              : 'bg-white text-gray-700 border-gray-300 hover:border-indigo-400'
                                          }`}
                                        >
                                          {seat.row}
                                          {seat.number}
                                        </button>
                                      )
                                    })}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            )
          })}
        </div>
      )}

      {/* STEP 6: REVIEW & PUBLISH */}
      {step === 5 && (
        <div className="bg-white rounded-xl border border-gray-200 p-6 space-y-4">
          <h2 className="text-lg font-semibold text-gray-900">Step 6: Review & Publish</h2>
          <div className="space-y-2 text-sm text-gray-700">
            <p><strong>Event:</strong> {eventData.name}</p>
            <p><strong>Sessions:</strong> {sessions.length}</p>
            <p><strong>Ticket Tiers:</strong> {tiers.map((t) => `${t.name} (${t.price})`).join(', ')}</p>
          </div>
          <div className="flex items-center justify-end gap-3 pt-4 border-t border-gray-100">
            <button
              type="button"
              disabled={loading}
              onClick={() => handleSubmit('draft')}
              className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 disabled:opacity-50"
            >
              Save as Draft
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() => handleSubmit('published')}
              className="inline-flex items-center gap-2 px-5 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 disabled:opacity-50"
            >
              <CheckCircle2 className="w-4 h-4" />
              {loading ? 'Creating...' : 'Publish Event'}
            </button>
          </div>
        </div>
      )}

      {/* Wizard Navigation */}
      <div className="flex items-center justify-between">
        <button
          type="button"
          onClick={() => (step === 0 ? navigate('/organizer') : setStep(step - 1))}
          className="inline-flex items-center gap-1 px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50"
        >
          <ChevronLeft className="w-4 h-4" />
          {step === 0 ? 'Cancel' : 'Back'}
        </button>
        {step < STEPS.length - 1 && (
          <button
            type="button"
            onClick={() => {
              if (validateStep(step + 1)) setStep(step + 1)
            }}
            className="inline-flex items-center gap-1 px-5 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700"
          >
            Next
            <ChevronRight className="w-4 h-4" />
          </button>
        )}
      </div>
    </div>
  )
}
