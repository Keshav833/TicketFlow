import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { ErrorState } from '../Feedback'
import { AlertCircle } from 'lucide-react'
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
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    venue_id: 0,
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
        setError('Failed to load venues')
      } finally {
        setLoadingVenues(false)
      }
    }
    fetchVenues()
  }, [])

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const value = e.target.name === 'venue_id' ? parseInt(e.target.value, 10) : e.target.value
    setFormData({
      ...formData,
      [e.target.name]: value,
    })
    // Clear field-specific error when user edits
    if (fieldErrors[e.target.name]) {
      setFieldErrors(prev => {
        const updated = { ...prev }
        delete updated[e.target.name]
        return updated
      })
    }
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

    if (!formData.name || !formData.venue_id || !formData.starts_at) {
      setError('Please fill in all required fields')
      return
    }

    if (!validateForm()) {
      return
    }

    try {
      setLoading(true)
      
      // Convert datetime-local to ISO format and prepare payload
      const payload = {
        name: formData.name,
        description: formData.description,
        venue_id: formData.venue_id,
        starts_at: new Date(formData.starts_at).toISOString(),
        ends_at: formData.ends_at ? new Date(formData.ends_at).toISOString() : undefined,
      }

      await api.createOrganizerEvent(payload)

      // Reset form
      setFormData({
        name: '',
        description: '',
        venue_id: 0,
        starts_at: '',
        ends_at: '',
      })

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
    <div className="max-w-2xl">
      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="text-2xl font-bold text-gray-900 mb-6">Create New Event</h2>

        {error && <ErrorState title="Error" message={error} />}

        <form onSubmit={handleSubmit} className="space-y-6">
          {/* Event Name */}
          <div>
            <label className="block text-sm font-semibold text-gray-900 mb-2">
              Event Name *
            </label>
            <input
              type="text"
              name="name"
              value={formData.name}
              onChange={handleChange}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="Enter event name"
              required
            />
            {fieldErrors.name && (
              <p className="mt-1 text-sm text-red-600">{fieldErrors.name.join(', ')}</p>
            )}
          </div>

          {/* Description */}
          <div>
            <label className="block text-sm font-semibold text-gray-900 mb-2">
              Description
            </label>
            <textarea
              name="description"
              value={formData.description}
              onChange={handleChange}
              rows={4}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="Enter event description"
            />
            {fieldErrors.description && (
              <p className="mt-1 text-sm text-red-600">{fieldErrors.description.join(', ')}</p>
            )}
          </div>

          {/* Venue */}
          <div>
            <label className="block text-sm font-semibold text-gray-900 mb-2">
              Venue *
            </label>
            <select
              name="venue_id"
              value={formData.venue_id}
              onChange={handleChange}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              required
              disabled={loadingVenues}
            >
              <option value="0">{loadingVenues ? 'Loading venues...' : 'Select a venue'}</option>
              {venues.map(venue => (
                <option key={venue.id} value={venue.id}>
                  {venue.name}
                </option>
              ))}
            </select>
            {fieldErrors.venue_id && (
              <p className="mt-1 text-sm text-red-600">{fieldErrors.venue_id.join(', ')}</p>
            )}
          </div>

          {/* Date & Time */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-semibold text-gray-900 mb-2">
                Start Date & Time *
              </label>
              <input
                type="datetime-local"
                name="starts_at"
                value={formData.starts_at}
                onChange={handleChange}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                required
              />
              {fieldErrors.starts_at && (
                <p className="mt-1 text-sm text-red-600">{fieldErrors.starts_at.join(', ')}</p>
              )}
            </div>
            <div>
              <label className="block text-sm font-semibold text-gray-900 mb-2">
                End Date & Time
              </label>
              <input
                type="datetime-local"
                name="ends_at"
                value={formData.ends_at}
                onChange={handleChange}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              {fieldErrors.ends_at && (
                <p className="mt-1 text-sm text-red-600">{fieldErrors.ends_at.join(', ')}</p>
              )}
            </div>
          </div>

          {/* Buttons */}
          <div className="flex gap-4 pt-4">
            <button
              type="submit"
              disabled={loading || loadingVenues || !formData.venue_id}
              className="flex-1 px-6 py-3 bg-blue-600 text-white font-semibold rounded-lg hover:bg-blue-700 disabled:bg-gray-400 transition-colors"
            >
              {loading ? 'Creating...' : 'Create Event'}
            </button>
            <button
              type="reset"
              className="flex-1 px-6 py-3 bg-gray-200 text-gray-900 font-semibold rounded-lg hover:bg-gray-300 transition-colors"
            >
              Clear
            </button>
          </div>
        </form>

        {/* Info Box */}
        <div className="mt-6 bg-blue-50 rounded-lg p-4 flex gap-3">
          <AlertCircle className="w-5 h-5 text-blue-600 flex-shrink-0 mt-0.5" />
          <div className="text-sm text-blue-800">
            <p className="font-semibold mb-1">Event creation tips:</p>
            <ul className="space-y-1 text-xs list-disc list-inside">
              <li>All fields marked with * are required</li>
              <li>Events can be edited after creation</li>
              <li>Publish your event when you're ready to accept bookings</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  )
}
