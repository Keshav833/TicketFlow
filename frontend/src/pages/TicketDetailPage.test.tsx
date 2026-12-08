import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api'
import { AuthProvider } from '../auth/AuthProvider'
import { TicketDetailPage } from './TicketDetailPage'
import type { CustomerTicket } from '../types'

vi.mock('../api', () => ({
  api: {
    ticket: vi.fn(),
    ticketQr: vi.fn(),
    downloadTicket: vi.fn(),
  },
}))

const sampleTicket: CustomerTicket = {
  id: 101,
  ticket_number: 'TF-TKT-98765',
  status: 'issued',
  issued_at: '2027-03-01T10:00:00Z',
  used_at: null,
  booking_id: 42,
  booking_status: 'confirmed',
  price: '750.00',
  event_id: 21,
  event_name: 'Starlight Symphony',
  event_starts_at: '2027-04-15T19:30:00Z',
  event_ends_at: '2027-04-15T22:00:00Z',
  venue_name: 'Royal Opera House',
  venue_city: 'Mumbai',
  seat_row: 'C',
  seat_number: 14,
  tier_name: 'VIP Stalls',
  qr_available: true,
}

function renderWithRouter(ui: React.ReactNode, initialEntry = '/') {
  return render(
    <AuthProvider>
      <MemoryRouter initialEntries={[initialEntry]}>{ui}</MemoryRouter>
    </AuthProvider>,
  )
}

describe('TicketDetailPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('test_displays_qr_code_when_available', () => {
    it('displays qr code image when available from API', async () => {
      // Mock the ticket API response
      vi.mocked(api.ticket).mockResolvedValue({
        data: sampleTicket,
      } as never)

      // Mock the QR code image blob response
      const mockBlob = new Blob(['mock-qr-bytes'], { type: 'image/png' })
      vi.mocked(api.ticketQr).mockResolvedValue({
        data: mockBlob,
      } as never)

      // Mock URL.createObjectURL to return a testable blob URL
      const createObjectUrlSpy = vi
        .spyOn(window.URL, 'createObjectURL')
        .mockReturnValue('blob:http://localhost/mock-qr-blob-url')
      const revokeObjectUrlSpy = vi
        .spyOn(window.URL, 'revokeObjectURL')
        .mockImplementation(() => {})

      renderWithRouter(
        <Routes>
          <Route path="/my-tickets/:ticketId" element={<TicketDetailPage />} />
        </Routes>,
        '/my-tickets/101',
      )

      // Wait for ticket to load and QR image to be rendered
      const qrImage = await screen.findByAltText('Ticket QR Code')

      // Verify QR image is displayed with correct src
      expect(qrImage).toBeInTheDocument()
      expect(qrImage).toHaveAttribute('src', 'blob:http://localhost/mock-qr-blob-url')

      // Verify no error message is shown
      expect(screen.queryByText('QR image unavailable')).not.toBeInTheDocument()

      // Verify loading spinner is not visible
      expect(screen.queryByText('Loading QR code')).not.toBeInTheDocument()

      // Verify API calls
      expect(api.ticket).toHaveBeenCalledWith(101)
      expect(api.ticketQr).toHaveBeenCalledWith(101)

      createObjectUrlSpy.mockRestore()
      revokeObjectUrlSpy.mockRestore()
    })

    it('shows loading spinner while QR code is loading', async () => {
      vi.mocked(api.ticket).mockResolvedValue({
        data: sampleTicket,
      } as never)

      // Mock ticketQr to delay response
      vi.mocked(api.ticketQr).mockImplementation(
        () =>
          new Promise((resolve) => {
            setTimeout(() => {
              resolve({
                data: new Blob(['mock-qr-bytes'], { type: 'image/png' }),
              } as never)
            }, 100)
          }),
      )

      vi.spyOn(window.URL, 'createObjectURL').mockReturnValue('blob:http://localhost/mock-qr')
      vi.spyOn(window.URL, 'revokeObjectURL').mockImplementation(() => {})

      renderWithRouter(
        <Routes>
          <Route path="/my-tickets/:ticketId" element={<TicketDetailPage />} />
        </Routes>,
        '/my-tickets/101',
      )

      // Wait for ticket to load, then check for loading spinner
      await waitFor(() => {
        expect(api.ticket).toHaveBeenCalled()
      })

      // Loading spinner should appear initially
      expect(screen.getByText('Loading QR code')).toBeInTheDocument()

      // Eventually QR image should appear
      const qrImage = await screen.findByAltText('Ticket QR Code')
      expect(qrImage).toBeInTheDocument()
    })

    it('displays error message when QR code fails to load', async () => {
      vi.mocked(api.ticket).mockResolvedValue({
        data: sampleTicket,
      } as never)

      // Mock ticketQr to fail
      vi.mocked(api.ticketQr).mockRejectedValue(new Error('QR load failed'))

      renderWithRouter(
        <Routes>
          <Route path="/my-tickets/:ticketId" element={<TicketDetailPage />} />
        </Routes>,
        '/my-tickets/101',
      )

      // Wait for error to appear
      const errorMessage = await screen.findByText('QR image unavailable')
      expect(errorMessage).toBeInTheDocument()

      // QR image should not be in document
      expect(screen.queryByAltText('Ticket QR Code')).not.toBeInTheDocument()
    })

    it('displays fallback when QR is not available', async () => {
      const ticketWithoutQr = { ...sampleTicket, qr_available: false }
      vi.mocked(api.ticket).mockResolvedValue({
        data: ticketWithoutQr,
      } as never)

      renderWithRouter(
        <Routes>
          <Route path="/my-tickets/:ticketId" element={<TicketDetailPage />} />
        </Routes>,
        '/my-tickets/101',
      )

      // Wait for fallback message
      const fallback = await screen.findByText('No QR generated')
      expect(fallback).toBeInTheDocument()

      // QR image should not be in document
      expect(screen.queryByAltText('Ticket QR Code')).not.toBeInTheDocument()
    })

    it('displays ticket details correctly', async () => {
      vi.mocked(api.ticket).mockResolvedValue({
        data: sampleTicket,
      } as never)

      const mockBlob = new Blob(['mock-qr-bytes'], { type: 'image/png' })
      vi.mocked(api.ticketQr).mockResolvedValue({
        data: mockBlob,
      } as never)

      vi.spyOn(window.URL, 'createObjectURL').mockReturnValue('blob:http://localhost/mock-qr')
      vi.spyOn(window.URL, 'revokeObjectURL').mockImplementation(() => {})

      renderWithRouter(
        <Routes>
          <Route path="/my-tickets/:ticketId" element={<TicketDetailPage />} />
        </Routes>,
        '/my-tickets/101',
      )

      // Verify ticket details are displayed
      await waitFor(() => {
        expect(screen.getByText('Starlight Symphony')).toBeInTheDocument()
        expect(screen.getByText('Royal Opera House')).toBeInTheDocument()
        expect(screen.getByText('VIP Stalls')).toBeInTheDocument()
        expect(screen.getByText('TF-TKT-98765')).toBeInTheDocument()
      })
    })

    it('handles invalid ticket ID gracefully', async () => {
      renderWithRouter(
        <Routes>
          <Route path="/my-tickets/:ticketId" element={<TicketDetailPage />} />
        </Routes>,
        '/my-tickets/invalid',
      )

      // Should show error for invalid ticket ID
      const errorMessage = await screen.findByText('Invalid ticket reference.')
      expect(errorMessage).toBeInTheDocument()

      // API should not be called
      expect(api.ticket).not.toHaveBeenCalled()
    })

    it('handles API error when fetching ticket', async () => {
      vi.mocked(api.ticket).mockRejectedValue({
        isAxiosError: true,
        response: { data: { detail: 'Ticket not found' } },
      } as never)

      renderWithRouter(
        <Routes>
          <Route path="/my-tickets/:ticketId" element={<TicketDetailPage />} />
        </Routes>,
        '/my-tickets/101',
      )

      // Should show error message
      const errorMessage = await screen.findByText('Ticket not found')
      expect(errorMessage).toBeInTheDocument()
    })
  })

  describe('download and print functionality', () => {
    it('downloads ticket PDF when button is clicked', async () => {
      vi.mocked(api.ticket).mockResolvedValue({
        data: sampleTicket,
      } as never)

      const mockPdfBlob = new Blob(['mock-pdf-bytes'], { type: 'application/pdf' })
      vi.mocked(api.ticketQr).mockResolvedValue({
        data: new Blob(),
      } as never)
      vi.mocked(api.downloadTicket).mockResolvedValue({
        data: mockPdfBlob,
      } as never)

      vi.spyOn(window.URL, 'createObjectURL').mockReturnValue('blob:http://localhost/mock-pdf')
      vi.spyOn(window.URL, 'revokeObjectURL').mockImplementation(() => {})

      renderWithRouter(
        <Routes>
          <Route path="/my-tickets/:ticketId" element={<TicketDetailPage />} />
        </Routes>,
        '/my-tickets/101',
      )

      const downloadBtn = await screen.findByRole('button', { name: /download ticket pdf/i })
      await userEvent.click(downloadBtn)

      expect(api.downloadTicket).toHaveBeenCalledWith(101)
    })

    it('prints ticket when print button is clicked', async () => {
      vi.mocked(api.ticket).mockResolvedValue({
        data: sampleTicket,
      } as never)

      vi.mocked(api.ticketQr).mockResolvedValue({
        data: new Blob(),
      } as never)

      vi.spyOn(window.URL, 'createObjectURL').mockReturnValue('blob:http://localhost/mock-qr')
      vi.spyOn(window.URL, 'revokeObjectURL').mockImplementation(() => {})

      const printSpy = vi.spyOn(window, 'print').mockImplementation(() => {})

      renderWithRouter(
        <Routes>
          <Route path="/my-tickets/:ticketId" element={<TicketDetailPage />} />
        </Routes>,
        '/my-tickets/101',
      )

      const printBtn = await screen.findByRole('button', { name: /print ticket/i })
      await userEvent.click(printBtn)

      expect(printSpy).toHaveBeenCalled()
      printSpy.mockRestore()
    })
  })

  describe('QR modal functionality', () => {
    it('opens and closes enlarged QR modal', async () => {
      vi.mocked(api.ticket).mockResolvedValue({
        data: sampleTicket,
      } as never)

      const mockBlob = new Blob(['mock-qr-bytes'], { type: 'image/png' })
      vi.mocked(api.ticketQr).mockResolvedValue({
        data: mockBlob,
      } as never)

      vi.spyOn(window.URL, 'createObjectURL').mockReturnValue('blob:http://localhost/mock-qr')
      vi.spyOn(window.URL, 'revokeObjectURL').mockImplementation(() => {})

      renderWithRouter(
        <Routes>
          <Route path="/my-tickets/:ticketId" element={<TicketDetailPage />} />
        </Routes>,
        '/my-tickets/101',
      )

      const enlargeBtn = await screen.findByRole('button', { name: /enlarge qr/i })
      await userEvent.click(enlargeBtn)

      expect(await screen.findByRole('dialog')).toBeInTheDocument()
      expect(screen.getByText('Ticket QR Code')).toBeInTheDocument()

      const closeBtn = screen.getByRole('button', { name: /close enlarged qr/i })
      await userEvent.click(closeBtn)

      expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    })
  })
})
