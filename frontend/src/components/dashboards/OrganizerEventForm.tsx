import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { ErrorState } from '../Feedback'
import { AlertCircle, Calendar, MapPin, FileText, Clock, Building2, Sparkles, CheckCircle2 } from 'lucide-react'
import { api } from '../../api'
import type { Venue } from '../../types'

interface Props {
  onEventCreated: () => void
}

export default function OrganizerEventForm({ onEventCreated }: Props) {
  const navigate = useNavigate()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string[]>>({})
  const [venues, setVenues] = useState<Venue[]>([])
  const [loadingVenues, setLoadingVenues] = useState(true)
  const [showSuggestions, setShowSuggestions] = useState(false)
  const [filteredVenues, setFilteredVenues] = useState<Venue[]>([])
  const [selectedVenue, setSelectedVenue] = useState<Venue | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const suggestionsRef = useRef<HTMLDivElement>(null)
  
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    venue_name: '',
    venue_address: '',
    venue_city: '',
    starts_at: '',
    ends_at: '',
  })

  // Fetch venues on mount
  useEffect(() => {
    const fetchVenues = async () => {
      try {
        setLoadingVenues(true)
        const response = await api.listVenues()
        setVenues(response.data.results || [])
      } catch (err) {
        console.error('Failed to load venues:', err)
      } finally {
        setLoadingVenues(false)
      }
    }
    fetchVenues()
  }, [])

  // Close suggestions when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (
        suggestionsRef.current &&
        !suggestionsRef.current.contains(event.target as Node) &&
        inputRef.current &&
        !inputRef.current.contains(event.target as Node)
      ) {
        setShowSuggestions(false)
      }
    }

    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    const { name, value } = e.target
    
    setFormData({
      ...formData,
      [name]: value,
    })
    
    // Clear field-specific error when user edits
    if (fieldErrors[name]) {
      setFieldErrors(prev => {
        const updated = { ...prev }
        delete updated[name]
        return updated
      })
    }
  }

  const handleVenueInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value
    setFormData({ ...formData, venue_name: value })
    setSelectedVenue(null)
    
    // Filter venues based on input
    if (value.trim()) {
      const filtered = venues.filter(venue =>
        venue.name.toLowerCase().includes(value.toLowerCase()) ||
        venue.city.toLowerCase().includes(value.toLowerCase())
      )
      setFilteredVenues(filtered)
      setShowSuggestions(true)
    } else {
      setFilteredVenues([])
      setShowSuggestions(false)
    }
    
    // Clear venue error
    if (fieldErrors.venue_name || fieldErrors.venue) {
      setFieldErrors(prev => {
        const updated = { ...prev }
        delete updated.venue_name
        delete updated.venue
        return updated
      })
    }
  }

  const selectVenue = (venue: Venue) => {
    setSelectedVenue(venue)
    setFormData({
      ...formData,
      venue_name: venue.name,
      venue_address: venue.address || '',
      venue_city: venue.city || '',
    })
    setShowSuggestions(false)
  }

  const validateForm = (): boolean => {
    const errors: Record<string, string[]> = {}
    
    // Check start time is in the future
    const startDate = new Date(formData.starts_at)
    const now = new Date()
    if (startDate <= now) {
      errors.starts_at = ['Start time must be in the future']
    }

    // Check end time is after start time
    if (formData.ends_at) {
      const endDate = new Date(formData.ends_at)
      if (endDate <= startDate) {
        errors.ends_at = ['End time must be after start time']
      }
    }

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors)
      return false
    }

    return true
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setFieldErrors({})

    if (!formData.name || !formData.venue_name || !formData.starts_at) {
      setError('Please fill in all required fields')
      return
    }

    if (!validateForm()) {
      return
    }

    try {
      setLoading(true)
      
      // Prepare payload - use venue_id if existing venue selected, otherwise send venue details
      const payload: any = {
        name: formData.name,
        description: formData.description,
        starts_at: new Date(formData.starts_at).toISOString(),
        ends_at: formData.ends_at ? new Date(formData.ends_at).toISOString() : undefined,
      }

      if (selectedVenue) {
        // Use existing venue
        payload.venue_id = selectedVenue.id
      } else {
        // Create new venue
        payload.venue_name = formData.venue_name
        payload.venue_address = formData.venue_address
        payload.venue_city = formData.venue_city
      }

      await api.createOrganizerEvent(payload)

      // Reset form
      setFormData({
        name: '',
        description: '',
        venue_name: '',
        venue_address: '',
        venue_city: '',
        starts_at: '',
        ends_at: '',
      })
      setSelectedVenue(null)

      // Notify parent
      onEventCreated()

      // Redirect to organizer dashboard
      navigate('/organizer')
    } catch (err: any) {
      // Parse backend validation errors
      if (err.response?.data?.errors) {
        setFieldErrors(err.response.data.errors)
      }
      
      // Show general error message
      const message = err.response?.data?.message || err.message || 'Failed to create event'
      setError(message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="organizer-form-container">
      <div className="organizer-form-card">
        <div className="organizer-form-header">
          <Sparkles size={22} className="form-header-icon" />
          <div>
            <h2>Create New Event</h2>
            <p>Fill in the details to create your event. All required fields are marked with *</p>
          </div>
        </div>

        {error && (
          <div className="form-error-banner" role="alert">
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="organizer-form">
          {/* Event Name */}
          <div className="form-field">
            <label htmlFor="event-name" className="form-label">
              <FileText size={16} />
              <span>Event Name *</span>
            </label>
            <input
              id="event-name"
              type="text"
              name="name"
              value={formData.name}
              onChange={handleChange}
              className="form-input"
              placeholder="e.g., Summer Music Festival 2024"
              required
            />
            {fieldErrors.name && (
              <p className="field-error">{fieldErrors.name.join(', ')}</p>
            )}
          </div>

          {/* Description */}
          <div className="form-field">
            <label htmlFor="event-description" className="form-label">
              <FileText size={16} />
              <span>Description</span>
            </label>
            <textarea
              id="event-description"
              name="description"
              value={formData.description}
              onChange={handleChange}
              rows={4}
              className="form-textarea"
              placeholder="Tell attendees what makes this event special..."
            />
            {fieldErrors.description && (
              <p className="field-error">{fieldErrors.description.join(', ')}</p>
            )}
          </div>

          {/* Venue with Autocomplete */}
          <div className="form-field venue-field">
            <label htmlFor="venue-name" className="form-label">
              <MapPin size={16} />
              <span>Venue *</span>
              {selectedVenue && (
                <span className="venue-badge venue-badge-existing">
                  <CheckCircle2 size={12} /> Existing venue
                </span>
              )}
              {!selectedVenue && formData.venue_name && (
                <span className="venue-badge venue-badge-new">
                  <Building2 size={12} /> New venue
                </span>
              )}
            </label>
            <div className="venue-input-wrapper">
              <input
                ref={inputRef}
                id="venue-name"
                type="text"
                name="venue_name"
                value={formData.venue_name}
                onChange={handleVenueInputChange}
                onFocus={() => formData.venue_name && setShowSuggestions(true)}
                className="form-input"
                placeholder={loadingVenues ? "Loading venues..." : "Start typing venue name..."}
                required
                disabled={loadingVenues}
                autoComplete="off"
              />
              
              {/* Autocomplete Suggestions */}
              {showSuggestions && filteredVenues.length > 0 && (
                <div ref={suggestionsRef} className="venue-suggestions">
                  {filteredVenues.map(venue => (
                    <button
                      key={venue.id}
                      type="button"
                      onClick={() => selectVenue(venue)}
                      className="venue-suggestion-item"
                    >
                      <div>
                        <strong>{venue.name}</strong>
                        <small>{venue.city}</small>
                      </div>
                      <MapPin size={14} />
                    </button>
                  ))}
                </div>
              )}
            </div>
            
            {fieldErrors.venue_name && (
              <p className="field-error">{fieldErrors.venue_name.join(', ')}</p>
            )}
            {fieldErrors.venue && (
              <p className="field-error">{fieldErrors.venue.join(', ')}</p>
            )}
          </div>

          {/* Show address/city fields when creating new venue */}
          {!selectedVenue && formData.venue_name && (
            <div className="new-venue-fields">
              <div className="new-venue-header">
                <Building2 size={16} />
                <strong>New Venue Details</strong>
                <span>(Optional - can be added later)</span>
              </div>
              
              <div className="form-field">
                <label htmlFor="venue-address" className="form-label">
                  <span>Address</span>
                </label>
                <input
                  id="venue-address"
                  type="text"
                  name="venue_address"
                  value={formData.venue_address}
                  onChange={handleChange}
                  className="form-input form-input-sm"
                  placeholder="Enter venue address"
                />
              </div>
              
              <div className="form-field">
                <label htmlFor="venue-city" className="form-label">
                  <span>City</span>
                </label>
                <input
                  id="venue-city"
                  type="text"
                  name="venue_city"
                  value={formData.venue_city}
                  onChange={handleChange}
                  className="form-input form-input-sm"
                  placeholder="Enter city"
                />
              </div>
            </div>
          )}

          {/* Date & Time */}
          <div className="form-field-row">
            <div className="form-field">
              <label htmlFor="starts-at" className="form-label">
                <Calendar size={16} />
                <span>Start Date & Time *</span>
              </label>
              <input
                id="starts-at"
                type="datetime-local"
                name="starts_at"
                value={formData.starts_at}
                onChange={handleChange}
                className="form-input"
                required
              />
              {fieldErrors.starts_at && (
                <p className="field-error">{fieldErrors.starts_at.join(', ')}</p>
              )}
            </div>
            
            <div className="form-field">
              <label htmlFor="ends-at" className="form-label">
                <Clock size={16} />
                <span>End Date & Time</span>
              </label>
              <input
                id="ends-at"
                type="datetime-local"
                name="ends_at"
                value={formData.ends_at}
                onChange={handleChange}
                className="form-input"
              />
              {fieldErrors.ends_at && (
                <p className="field-error">{fieldErrors.ends_at.join(', ')}</p>
              )}
            </div>
          </div>

          {/* Buttons */}
          <div className="form-actions">
            <button
              type="submit"
              disabled={loading || loadingVenues || !formData.venue_name}
              className="button button-primary button-full"
            >
              {loading ? 'Creating event...' : 'Create Event'}
            </button>
            <button
              type="reset"
              onClick={() => {
                setFormData({
                  name: '',
                  description: '',
                  venue_name: '',
                  venue_address: '',
                  venue_city: '',
                  starts_at: '',
                  ends_at: '',
                })
                setSelectedVenue(null)
                setFieldErrors({})
                setError(null)
              }}
              className="button button-secondary button-full"
            >
              Clear Form
            </button>
          </div>
        </form>

        {/* Info Box */}
        <div className="form-help-box">
          <AlertCircle size={18} />
          <div>
            <strong>Quick tips for creating events</strong>
            <ul>
              <li>Start typing the venue name to search existing venues</li>
              <li>If the venue doesn't exist, we'll create it for you</li>
              <li>You can edit event details after creation</li>
              <li>Remember to set up ticket tiers and seating after creating the event</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  )
}
