import { useEffect, useRef, useState } from 'react'
import { useAuth } from '../../auth/AuthProvider'
import { ErrorState, LoadingState } from '../../components/Feedback'
import { Smartphone, CheckCircle, AlertCircle, ChevronDown } from 'lucide-react'
import type { QRScanResult, CheckInResult } from '../../types/dashboards'

export default function StaffScanner() {
  const { user } = useAuth()
  const [eventId, setEventId] = useState<string>('')
  const [events, setEvents] = useState<Array<{ id: number; name: string }>>([])
  const [scanning, setScanning] = useState(false)
  const [lastScan, setLastScan] = useState<CheckInResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const manualInputRef = useRef<HTMLInputElement>(null)
  const debugModeRef = useRef(false)

  useEffect(() => {
    if (user?.role !== 'staff' && user?.role !== 'admin') {
      setError('You do not have permission to access the scanner')
      return
    }

    fetchAssignedEvents()
  }, [user])

  const fetchAssignedEvents = async () => {
    try {
      const response = await fetch('/api/organizer/events/', {
        headers: { 'Authorization': `Bearer ${localStorage.getItem('access_token')}` },
      })
      if (!response.ok) throw new Error('Failed to load events')
      const data = await response.json()
      const eventList = (data.results || data).map((e: any) => ({ id: e.id, name: e.name }))
      setEvents(eventList)
      if (eventList.length > 0) setEventId(String(eventList[0].id))
    } catch (err) {
      setError('Failed to load assigned events')
    }
  }

  const handleCheckIn = async (ticketToken: string) => {
    if (!eventId) {
      setLastScan({ success: false, message: 'Please select an event', error: 'No event selected' })
      return
    }

    try {
      setLoading(true)
      const response = await fetch('/api/tickets/check-in/', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${localStorage.getItem('access_token')}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ token: ticketToken }),
      })

      const data = await response.json()

      if (!response.ok) {
        setLastScan({
          success: false,
          message: data.detail || 'Check-in failed',
          error: data.error,
        })
        return
      }

      setLastScan({
        success: true,
        message: 'Ticket checked in successfully',
        ticket: data,
      })
    } catch (err) {
      setLastScan({
        success: false,
        message: 'Network error',
        error: err instanceof Error ? err.message : 'Unknown error',
      })
    } finally {
      setLoading(false)
      if (manualInputRef.current) {
        manualInputRef.current.value = ''
        manualInputRef.current.focus()
      }
    }
  }

  const handleManualInput = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      const token = (e.target as HTMLInputElement).value.trim()
      if (token) {
        handleCheckIn(token)
      }
    }
  }

  if (!user || (user.role !== 'staff' && user.role !== 'admin')) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <ErrorState
          title="Access Denied"
          message="You must be a staff member to use the scanner"
        />
      </div>
    )
  }

  return (
    <main className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-50">
      <div className="max-w-2xl mx-auto px-4 py-8">
        {/* Header */}
        <div className="text-center mb-8">
          <div className="flex justify-center mb-4">
            <Smartphone className="w-12 h-12 text-blue-600" />
          </div>
          <h1 className="text-3xl font-bold text-gray-900">Check-In Scanner</h1>
          <p className="text-gray-600 mt-2">Scan or enter ticket tokens to check in guests</p>
        </div>

        {/* Error Alert */}
        {error && (
          <div className="mb-6 bg-red-50 border border-red-200 rounded-lg p-4">
            <p className="text-red-800">{error}</p>
          </div>
        )}

        {/* Event Selection */}
        {events.length > 0 && (
          <div className="bg-white rounded-lg shadow-lg p-6 mb-6">
            <label className="block text-sm font-semibold text-gray-900 mb-3">Select Event</label>
            <div className="relative">
              <select
                value={eventId}
                onChange={(e) => setEventId(e.target.value)}
                className="w-full px-4 py-3 bg-white border border-gray-300 rounded-lg appearance-none cursor-pointer text-gray-900 focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                {events.map((event) => (
                  <option key={event.id} value={event.id}>
                    {event.name}
                  </option>
                ))}
              </select>
              <ChevronDown className="absolute right-3 top-3.5 w-5 h-5 text-gray-400 pointer-events-none" />
            </div>
          </div>
        )}

        {/* Input Areas */}
        <div className="space-y-6 mb-8">
          {/* QR Scanner Placeholder */}
          <div className="bg-white rounded-lg shadow-lg p-8 border-2 border-dashed border-gray-300">
            <div className="text-center text-gray-600">
              <p className="mb-2">📱 QR Code Scanner</p>
              <p className="text-sm">Mobile browser camera access required for QR scanning</p>
              <p className="text-xs text-gray-500 mt-2">(Feature available on devices with camera support)</p>
            </div>
          </div>

          {/* Manual Ticket Input */}
          <div className="bg-white rounded-lg shadow-lg p-6">
            <label className="block text-sm font-semibold text-gray-900 mb-3">Manual Ticket Entry</label>
            <input
              ref={manualInputRef}
              type="text"
              placeholder="Enter ticket token or QR code data"
              onKeyDown={handleManualInput}
              disabled={loading}
              className="w-full px-4 py-3 border border-gray-300 rounded-lg text-lg tracking-wider font-mono focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
              autoFocus
            />
            <p className="text-xs text-gray-500 mt-2">Press Enter to submit</p>
          </div>
        </div>

        {/* Result Display */}
        {lastScan && (
          <div
            className={`rounded-lg shadow-lg p-6 mb-6 ${
              lastScan.success
                ? 'bg-green-50 border-l-4 border-green-500'
                : 'bg-red-50 border-l-4 border-red-500'
            }`}
          >
            <div className="flex gap-4">
              <div className="flex-shrink-0">
                {lastScan.success ? (
                  <CheckCircle className="w-6 h-6 text-green-600" />
                ) : (
                  <AlertCircle className="w-6 h-6 text-red-600" />
                )}
              </div>
              <div className="flex-1">
                <p className={`font-semibold mb-2 ${lastScan.success ? 'text-green-900' : 'text-red-900'}`}>
                  {lastScan.message}
                </p>
                {lastScan.ticket && (
                  <div className="bg-white rounded p-4 space-y-2 text-sm">
                    <TicketDetail label="Ticket #" value={lastScan.ticket.ticket_number} />
                    <TicketDetail label="Customer" value={lastScan.ticket.customer_name} />
                    <TicketDetail label="Event" value={lastScan.ticket.event_name} />
                    <TicketDetail label="Seat" value={`${lastScan.ticket.seat_row}${lastScan.ticket.seat_number}`} />
                    <TicketDetail label="Tier" value={lastScan.ticket.tier_name} />
                    <TicketDetail label="Status" value={lastScan.ticket.status} />
                  </div>
                )}
                {lastScan.error && (
                  <p className={`text-sm ${lastScan.success ? 'text-green-800' : 'text-red-800'}`}>
                    {lastScan.error}
                  </p>
                )}
              </div>
            </div>
          </div>
        )}

        {loading && (
          <div className="bg-blue-50 rounded-lg p-6 text-center">
            <LoadingState label="Processing check-in" />
          </div>
        )}

        {/* Instructions */}
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="font-semibold text-gray-900 mb-4">Instructions</h3>
          <ol className="space-y-3 text-sm text-gray-700">
            <li className="flex gap-3">
              <span className="font-semibold text-blue-600">1.</span>
              <span>Select the event you are checking guests into</span>
            </li>
            <li className="flex gap-3">
              <span className="font-semibold text-blue-600">2.</span>
              <span>Scan QR codes using the camera or paste ticket tokens</span>
            </li>
            <li className="flex gap-3">
              <span className="font-semibold text-blue-600">3.</span>
              <span>A confirmation message will appear for each successful check-in</span>
            </li>
            <li className="flex gap-3">
              <span className="font-semibold text-blue-600">4.</span>
              <span>Invalid or already-used tickets will show an error message</span>
            </li>
          </ol>
        </div>
      </div>
    </main>
  )
}

function TicketDetail({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between">
      <span className="text-gray-600">{label}</span>
      <span className="font-semibold text-gray-900">{value}</span>
    </div>
  )
}
