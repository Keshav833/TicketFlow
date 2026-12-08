import { useEffect, useState } from 'react'
import { Building2, Plus, Grid, MapPin, CheckCircle2, AlertCircle, Tag } from 'lucide-react'
import { api } from '../../api'
import type { Venue, VenueSpace, VenueSeat } from '../../types'
import { LoadingState, ErrorState } from '../Feedback'

const CATEGORY_COLORS = [
  'bg-indigo-600 text-white border-indigo-600',
  'bg-amber-500 text-white border-amber-500',
  'bg-cyan-600 text-white border-cyan-600',
  'bg-emerald-600 text-white border-emerald-600',
  'bg-rose-600 text-white border-rose-600',
  'bg-purple-600 text-white border-purple-600',
]

function getCategoryColor(category: string, categories: string[]): string {
  const idx = categories.indexOf(category)
  return CATEGORY_COLORS[(idx >= 0 ? idx : 0) % CATEGORY_COLORS.length]
}

function groupSeatsByRow(seats: VenueSeat[]): Array<[string, VenueSeat[]]> {
  const map = new Map<string, VenueSeat[]>()
  for (const seat of seats) {
    const list = map.get(seat.row) || []
    list.push(seat)
    map.set(seat.row, list)
  }
  const entries = Array.from(map.entries()).sort(([a], [b]) =>
    a.length !== b.length ? a.length - b.length : a.localeCompare(b)
  )
  for (const [, rowSeats] of entries) {
    rowSeats.sort((a, b) => a.number - b.number)
  }
  return entries
}

export default function OrganizerVenues() {
  const [venues, setVenues] = useState<Venue[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  const [selectedVenue, setSelectedVenue] = useState<Venue | null>(null)
  const [spaces, setSpaces] = useState<VenueSpace[]>([])
  const [loadingSpaces, setLoadingSpaces] = useState(false)

  // New Venue Form
  const [showNewVenue, setShowNewVenue] = useState(false)
  const [newVenue, setNewVenue] = useState({ name: '', address: '', city: '' })
  const [savingVenue, setSavingVenue] = useState(false)

  // New Space Form
  const [newSpace, setNewSpace] = useState({ name: '', capacity: 100, is_active: true })
  const [savingSpace, setSavingSpace] = useState(false)

  // Seat Generator Form
  const [genSpaceId, setGenSpaceId] = useState<number | null>(null)
  const [genConfig, setGenConfig] = useState({
    rows: 5,
    seats_per_row: 10,
    start_row: 'A',
    start_number: 1,
  })
  const [generatingSeats, setGeneratingSeats] = useState(false)

  // Visual Seat & Category Manager
  const [activeSeatSpaceId, setActiveSeatSpaceId] = useState<number | null>(null)
  const [spaceSeats, setSpaceSeats] = useState<VenueSeat[]>([])
  const [loadingSeats, setLoadingSeats] = useState(false)
  const [selectedSeatIds, setSelectedSeatIds] = useState<number[]>([])
  const [assignCategory, setAssignCategory] = useState('VIP')
  const [assigningCategory, setAssigningCategory] = useState(false)

  const fetchVenues = async () => {
    try {
      setLoading(true)
      const { data } = await api.listOrganizerVenues()
      setVenues(Array.isArray(data) ? data : data.results || [])
    } catch (err) {
      setError('Failed to load venues.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchVenues()
  }, [])

  const selectVenue = async (venue: Venue) => {
    setSelectedVenue(venue)
    setGenSpaceId(null)
    setError(null)
    setSuccessMsg(null)
    try {
      setLoadingSpaces(true)
      const { data } = await api.listVenueSpaces(venue.id)
      const list = Array.isArray(data) ? data : data.results || []
      setSpaces(list)
    } catch {
      setSpaces([])
    } finally {
      setLoadingSpaces(false)
    }
  }

  const handleCreateVenue = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setSuccessMsg(null)
    try {
      setSavingVenue(true)
      const { data } = await api.createOrganizerVenue(newVenue)
      setNewVenue({ name: '', address: '', city: '' })
      setShowNewVenue(false)
      setSuccessMsg(`Venue "${data.name}" created.`)
      await fetchVenues()
      selectVenue(data)
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to create venue.')
    } finally {
      setSavingVenue(false)
    }
  }

  const handleCreateSpace = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedVenue) return
    setError(null)
    setSuccessMsg(null)
    try {
      setSavingSpace(true)
      const { data } = await api.createOrganizerVenueSpace(selectedVenue.id, newSpace)
      setNewSpace({ name: '', capacity: 100, is_active: true })
      setSuccessMsg(`Space "${data.name}" added to ${selectedVenue.name}.`)
      await selectVenue(selectedVenue)
      await fetchVenues()
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to add venue space.')
    } finally {
      setSavingSpace(false)
    }
  }

  const loadSpaceSeats = async (venueId: number, spaceId: number) => {
    try {
      setLoadingSeats(true)
      const { data } = await api.listVenueSeats(venueId, spaceId)
      const list = Array.isArray(data) ? data : data.results || []
      setSpaceSeats(list)
      setSelectedSeatIds([])
    } catch {
      setSpaceSeats([])
    } finally {
      setLoadingSeats(false)
    }
  }

  const handleGenerateSeats = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedVenue || !genSpaceId) return
    setError(null)
    setSuccessMsg(null)
    try {
      setGeneratingSeats(true)
      const { data } = await api.generateSpaceSeats(selectedVenue.id, genSpaceId, genConfig)
      setSuccessMsg(
        `Generated ${data.created_count} new physical seat(s). Total seats in space: ${data.total_space_seats}.`
      )
      const targetSpaceId = genSpaceId
      setGenSpaceId(null)
      setActiveSeatSpaceId(targetSpaceId)
      await loadSpaceSeats(selectedVenue.id, targetSpaceId)
      await fetchVenues()
    } catch (err: any) {
      const resp = err?.response?.data
      setError(resp?.detail || JSON.stringify(resp) || 'Failed to generate seats.')
    } finally {
      setGeneratingSeats(false)
    }
  }

  const handleAssignCategory = async () => {
    if (!selectedVenue || !activeSeatSpaceId || selectedSeatIds.length === 0) return
    const cat = assignCategory.trim()
    if (!cat) {
      setError('Please enter a category name.')
      return
    }
    setError(null)
    setSuccessMsg(null)
    try {
      setAssigningCategory(true)
      const { data } = await api.assignSpaceSeatCategory(selectedVenue.id, activeSeatSpaceId, {
        seat_ids: selectedSeatIds,
        category: cat,
      })
      setSuccessMsg(`Assigned ${data.updated_count} seat(s) to "${data.category}".`)
      await loadSpaceSeats(selectedVenue.id, activeSeatSpaceId)
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to assign category.')
    } finally {
      setAssigningCategory(false)
    }
  }

  if (loading) return <LoadingState label="Loading venues" />

  return (
    <div className="space-y-6">
      {error && <ErrorState title="Error" message={error} />}
      {successMsg && (
        <div className="flex items-center gap-2 p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-sm text-emerald-800">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-gray-900">My Venues</h2>
          <p className="text-sm text-gray-500">
            Create venues, add spaces, and generate physical seat layouts.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowNewVenue((v) => !v)}
          className="inline-flex items-center gap-1.5 px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700"
        >
          <Plus className="w-4 h-4" />
          New Venue
        </button>
      </div>

      {showNewVenue && (
        <form
          onSubmit={handleCreateVenue}
          className="bg-white rounded-xl border border-gray-200 p-5 space-y-4"
        >
          <h3 className="font-semibold text-gray-900">Create Venue</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <input
              type="text"
              required
              placeholder="Venue Name *"
              value={newVenue.name}
              onChange={(e) => setNewVenue({ ...newVenue, name: e.target.value })}
              className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
            />
            <input
              type="text"
              required
              placeholder="City *"
              value={newVenue.city}
              onChange={(e) => setNewVenue({ ...newVenue, city: e.target.value })}
              className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
            />
            <input
              type="text"
              required
              placeholder="Address *"
              value={newVenue.address}
              onChange={(e) => setNewVenue({ ...newVenue, address: e.target.value })}
              className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowNewVenue(false)}
              className="px-3 py-1.5 text-sm border border-gray-300 rounded-lg"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={savingVenue}
              className="px-4 py-1.5 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 disabled:opacity-50"
            >
              {savingVenue ? 'Saving...' : 'Save Venue'}
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Venue List */}
        <div className="space-y-2">
          {venues.length === 0 ? (
            <div className="p-6 bg-white rounded-xl border border-gray-200 text-center text-sm text-gray-500">
              No venues found. Click "New Venue" to create one.
            </div>
          ) : (
            venues.map((venue) => {
              const isSelected = selectedVenue?.id === venue.id
              return (
                <button
                  key={venue.id}
                  type="button"
                  onClick={() => selectVenue(venue)}
                  className={`w-full text-left p-4 rounded-xl border transition-colors ${
                    isSelected
                      ? 'bg-indigo-50 border-indigo-400'
                      : 'bg-white border-gray-200 hover:border-gray-300'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-gray-900 flex items-center gap-1.5">
                      <Building2 className="w-4 h-4 text-indigo-600" />
                      {venue.name}
                    </span>
                  </div>
                  <p className="text-xs text-gray-500 mt-1 flex items-center gap-1">
                    <MapPin className="w-3.5 h-3.5" />
                    {venue.city} — {venue.space_count ?? 0} spaces, {venue.seat_count ?? 0} seats
                  </p>
                </button>
              )
            })
          )}
        </div>

        {/* Selected Venue Spaces & Seat Generator */}
        <div className="lg:col-span-2">
          {!selectedVenue ? (
            <div className="p-8 bg-white rounded-xl border border-gray-200 text-center text-sm text-gray-500">
              Select a venue on the left to manage its spaces and seat layouts.
            </div>
          ) : (
            <div className="bg-white rounded-xl border border-gray-200 p-6 space-y-6">
              <div>
                <h3 className="text-lg font-semibold text-gray-900">{selectedVenue.name}</h3>
                <p className="text-sm text-gray-500">
                  {selectedVenue.address}, {selectedVenue.city}
                </p>
              </div>

              {/* Add Space */}
              <form onSubmit={handleCreateSpace} className="p-4 bg-gray-50 rounded-lg space-y-3">
                <h4 className="text-sm font-semibold text-gray-800">Add Venue Space</h4>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <input
                    type="text"
                    required
                    placeholder="Space Name (e.g., Main Hall) *"
                    value={newSpace.name}
                    onChange={(e) => setNewSpace({ ...newSpace, name: e.target.value })}
                    className="px-3 py-1.5 text-sm border border-gray-300 rounded-lg bg-white"
                  />
                  <input
                    type="number"
                    min="1"
                    required
                    placeholder="Capacity *"
                    value={newSpace.capacity}
                    onChange={(e) =>
                      setNewSpace({ ...newSpace, capacity: Number(e.target.value) })
                    }
                    className="px-3 py-1.5 text-sm border border-gray-300 rounded-lg bg-white"
                  />
                  <button
                    type="submit"
                    disabled={savingSpace}
                    className="px-4 py-1.5 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 disabled:opacity-50"
                  >
                    {savingSpace ? 'Adding...' : 'Add Space'}
                  </button>
                </div>
              </form>

              {/* Spaces List */}
              <div className="space-y-3">
                <h4 className="text-sm font-semibold text-gray-800">Venue Spaces</h4>
                {loadingSpaces ? (
                  <LoadingState label="Loading spaces" />
                ) : spaces.length === 0 ? (
                  <div className="flex items-center gap-2 p-3 bg-amber-50 border border-amber-200 rounded-lg text-sm text-amber-800">
                    <AlertCircle className="w-4 h-4 shrink-0" />
                    <span>No spaces configured yet. Add a space above.</span>
                  </div>
                ) : (
                  spaces.map((sp) => (
                    <div
                      key={sp.id}
                      className="border border-gray-200 rounded-lg p-4 space-y-3"
                    >
                      <div className="flex items-center justify-between">
                        <div>
                          <span className="font-medium text-gray-900">{sp.name}</span>
                          <span className="ml-2 text-xs text-gray-500">
                            Capacity: {sp.capacity}
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => {
                              if (activeSeatSpaceId === sp.id) {
                                setActiveSeatSpaceId(null)
                              } else {
                                setActiveSeatSpaceId(sp.id)
                                loadSpaceSeats(selectedVenue.id, sp.id)
                              }
                            }}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200"
                          >
                            <Tag className="w-3.5 h-3.5" />
                            Manage Seats & Categories
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              setGenSpaceId(genSpaceId === sp.id ? null : sp.id)
                            }
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-indigo-600 bg-indigo-50 rounded-lg hover:bg-indigo-100"
                          >
                            <Grid className="w-3.5 h-3.5" />
                            Generate Seats
                          </button>
                        </div>
                      </div>

                      {genSpaceId === sp.id && (
                        <form
                          onSubmit={handleGenerateSeats}
                          className="p-3 bg-gray-50 rounded-lg space-y-3 border border-gray-200"
                        >
                          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                            <div>
                              <label className="block text-xs text-gray-600 mb-1">Rows</label>
                              <input
                                type="number"
                                min="1"
                                max="50"
                                required
                                value={genConfig.rows}
                                onChange={(e) =>
                                  setGenConfig({ ...genConfig, rows: Number(e.target.value) })
                                }
                                className="w-full px-2 py-1 text-sm border border-gray-300 rounded bg-white"
                              />
                            </div>
                            <div>
                              <label className="block text-xs text-gray-600 mb-1">
                                Seats / Row
                              </label>
                              <input
                                type="number"
                                min="1"
                                max="100"
                                required
                                value={genConfig.seats_per_row}
                                onChange={(e) =>
                                  setGenConfig({
                                    ...genConfig,
                                    seats_per_row: Number(e.target.value),
                                  })
                                }
                                className="w-full px-2 py-1 text-sm border border-gray-300 rounded bg-white"
                              />
                            </div>
                            <div>
                              <label className="block text-xs text-gray-600 mb-1">
                                Start Row
                              </label>
                              <input
                                type="text"
                                maxLength={1}
                                required
                                value={genConfig.start_row}
                                onChange={(e) =>
                                  setGenConfig({
                                    ...genConfig,
                                    start_row: e.target.value.toUpperCase(),
                                  })
                                }
                                className="w-full px-2 py-1 text-sm border border-gray-300 rounded bg-white"
                              />
                            </div>
                            <div>
                              <label className="block text-xs text-gray-600 mb-1">
                                Start #
                              </label>
                              <input
                                type="number"
                                min="1"
                                required
                                value={genConfig.start_number}
                                onChange={(e) =>
                                  setGenConfig({
                                    ...genConfig,
                                    start_number: Number(e.target.value),
                                  })
                                }
                                className="w-full px-2 py-1 text-sm border border-gray-300 rounded bg-white"
                              />
                            </div>
                          </div>
                          <div className="flex items-center justify-between">
                            <span className="text-xs text-gray-500">
                              Will generate {genConfig.rows * genConfig.seats_per_row} seats
                            </span>
                            <button
                              type="submit"
                              disabled={generatingSeats}
                              className="px-3 py-1.5 text-xs font-medium text-white bg-indigo-600 rounded hover:bg-indigo-700 disabled:opacity-50"
                            >
                              {generatingSeats ? 'Generating...' : 'Confirm Generate'}
                            </button>
                          </div>
                        </form>
                      )}

                      {activeSeatSpaceId === sp.id && (
                        <div className="p-4 bg-gray-50 rounded-lg border border-gray-200 space-y-4">
                          {loadingSeats ? (
                            <LoadingState label="Loading seats" />
                          ) : spaceSeats.length === 0 ? (
                            <p className="text-xs text-gray-500">
                              No seats generated for this space yet. Click "Generate Seats" above.
                            </p>
                          ) : (
                            (() => {
                              const categories = Array.from(
                                new Set(spaceSeats.map((s) => s.category || 'Standard'))
                              )
                              return (
                                <>
                                  <div className="flex flex-wrap items-center justify-between gap-3">
                                    <div className="flex flex-wrap items-center gap-2">
                                      {categories.map((cat) => {
                                        const count = spaceSeats.filter(
                                          (s) => (s.category || 'Standard') === cat
                                        ).length
                                        return (
                                          <span
                                            key={cat}
                                            className={`px-2 py-0.5 text-xs font-medium rounded ${getCategoryColor(
                                              cat,
                                              categories
                                            )}`}
                                          >
                                            {cat}: {count}
                                          </span>
                                        )
                                      })}
                                    </div>
                                    <div className="flex items-center gap-2">
                                      <input
                                        type="text"
                                        list="venue-seat-categories"
                                        value={assignCategory}
                                        onChange={(e) => setAssignCategory(e.target.value)}
                                        placeholder="Category (e.g. VIP)"
                                        className="w-32 px-2 py-1 text-xs border border-gray-300 rounded bg-white"
                                      />
                                      <datalist id="venue-seat-categories">
                                        <option value="VIP" />
                                        <option value="Standard" />
                                        <option value="Regular" />
                                        <option value="Premium" />
                                      </datalist>
                                      <button
                                        type="button"
                                        disabled={selectedSeatIds.length === 0 || assigningCategory}
                                        onClick={handleAssignCategory}
                                        className="px-3 py-1 text-xs font-medium text-white bg-indigo-600 rounded hover:bg-indigo-700 disabled:opacity-50"
                                      >
                                        {assigningCategory
                                          ? 'Saving...'
                                          : `Assign (${selectedSeatIds.length})`}
                                      </button>
                                    </div>
                                  </div>

                                  <div className="p-3 bg-white border border-gray-200 rounded-lg space-y-2">
                                    <div className="w-full py-1 text-center text-xs font-semibold tracking-widest uppercase text-gray-500 bg-gray-100 rounded">
                                      Stage / Screen (Click row label or seats to select)
                                    </div>
                                    <div className="overflow-x-auto pb-1">
                                      <div className="inline-block min-w-full space-y-1.5">
                                        {groupSeatsByRow(spaceSeats).map(([rowLabel, rowSeats]) => {
                                          const rowIds = rowSeats.map((s) => s.id)
                                          const allRowSelected = rowIds.every((id) =>
                                            selectedSeatIds.includes(id)
                                          )
                                          return (
                                            <div key={rowLabel} className="flex items-center gap-2">
                                              <button
                                                type="button"
                                                onClick={() =>
                                                  setSelectedSeatIds((prev) =>
                                                    allRowSelected
                                                      ? prev.filter((id) => !rowIds.includes(id))
                                                      : Array.from(new Set([...prev, ...rowIds]))
                                                  )
                                                }
                                                className="w-7 text-xs font-bold text-indigo-600 hover:underline text-right shrink-0"
                                                title="Click to select/deselect entire row"
                                              >
                                                {rowLabel}
                                              </button>
                                              <div className="flex items-center gap-1.5 flex-nowrap">
                                                {rowSeats.map((seat) => {
                                                  const isSelected = selectedSeatIds.includes(seat.id)
                                                  const cat = seat.category || 'Standard'
                                                  return (
                                                    <button
                                                      key={seat.id}
                                                      type="button"
                                                      title={`${seat.row}${seat.number} (${cat})`}
                                                      onClick={() =>
                                                        setSelectedSeatIds((prev) =>
                                                          isSelected
                                                            ? prev.filter((id) => id !== seat.id)
                                                            : [...prev, seat.id]
                                                        )
                                                      }
                                                      className={`min-w-[2.25rem] px-1.5 py-1 text-xs font-medium rounded border shrink-0 transition-all ${getCategoryColor(
                                                        cat,
                                                        categories
                                                      )} ${
                                                        isSelected ? 'ring-2 ring-offset-1 ring-gray-900' : ''
                                                      }`}
                                                    >
                                                      {seat.row}
                                                      {seat.number}
                                                    </button>
                                                  )
                                                })}
                                              </div>
                                            </div>
                                          )
                                        })}
                                      </div>
                                    </div>
                                  </div>
                                </>
                              )
                            })()
                          )}
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
