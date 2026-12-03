import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api'
import { AuthProvider } from '../auth/AuthProvider'
import AdminDashboard from '../pages/admin/AdminDashboard'

const tokenState = vi.hoisted(() => ({ value: 'admin-token' as string | null }))

vi.mock('../api/client', () => ({
  tokenStore: {
    getAccess: () => tokenState.value,
    getRefresh: () => null,
    setTokens: vi.fn(),
    clear: vi.fn(),
  },
}))

vi.mock('../api', () => ({
  api: {
    currentUser: vi.fn(),
    adminSystemHealth: vi.fn(),
    adminUsers: vi.fn(),
    updateUserRole: vi.fn(),
    adminOrganizerApplications: vi.fn(),
    approveOrganizerApplication: vi.fn(),
    rejectOrganizerApplication: vi.fn(),
    adminAllEvents: vi.fn(),
    adminEventDetail: vi.fn(),
    adminAllBookings: vi.fn(),
    adminAllTickets: vi.fn(),
    adminStaffAssignments: vi.fn(),
    adminAssignStaff: vi.fn(),
    adminRevokeStaffAssignment: vi.fn(),
    adminPaymentAnalytics: vi.fn(),
    adminRefundTracking: vi.fn(),
    adminUpdateRefundStatus: vi.fn(),
    adminAuditLog: vi.fn(),
  },
}))

const mockHealth = {
  timestamp: '2027-01-01T12:00:00Z',
  users: { total: 12, by_role: { Admin: 1, Organizer: 3, Staff: 2, Customer: 6 }, new_30d: 4, active_7d: 8 },
  events: { total: 5, published: 5, cancelled: 0, upcoming: 4, past: 1, created_30d: 2 },
  bookings: { total: 20, by_status: { confirmed: 15 }, created_30d: 10, revenue_30d: '7500.00' },
  organizers: { total: 3, verified: 2, unverified: 1 },
  staff: { total: 2, active_assignments: 4 },
  audit: { recent_actions_7d: [] },
}

function renderAdminDashboard() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <AdminDashboard />
      </AuthProvider>
    </MemoryRouter>,
  )
}

describe('AdminDashboard', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    tokenState.value = 'admin-token'
    vi.mocked(api.currentUser).mockResolvedValue({
      data: { id: 1, username: 'superadmin', email: 'admin@ticketflow.test', role: 'admin' },
    } as any)
    vi.mocked(api.adminSystemHealth).mockResolvedValue({ data: mockHealth } as any)
    vi.mocked(api.adminUsers).mockResolvedValue({
      data: {
        results: [
          {
            id: 2,
            username: 'alice',
            email: 'alice@example.com',
            role: 'customer',
            role_display: 'Customer',
            first_name: 'Alice',
            last_name: 'Smith',
            is_active: true,
            date_joined: '2027-01-01T00:00:00Z',
            last_login: null,
            total_bookings: 3,
            total_events_organized: 0,
            total_staff_assignments: 0,
            audit_actions: 0,
          },
          {
            id: 3,
            username: 'gate_bob',
            email: 'bob@example.com',
            role: 'staff',
            role_display: 'Staff',
            first_name: 'Bob',
            last_name: 'Gate',
            is_active: true,
            date_joined: '2027-01-01T00:00:00Z',
            last_login: null,
            total_bookings: 0,
            total_events_organized: 0,
            total_staff_assignments: 1,
            audit_actions: 2,
          },
        ],
      },
    } as any)
    vi.mocked(api.updateUserRole).mockResolvedValue({ data: { new_role: 'organizer' } } as any)
    vi.mocked(api.adminAllEvents).mockResolvedValue({
      data: {
        count: 1,
        next: null,
        previous: null,
        results: [
          {
            id: 10,
            name: 'Indie Music Night',
            description: 'Live indie bands',
            starts_at: '2027-05-15T18:00:00Z',
            ends_at: '2027-05-15T22:00:00Z',
            created_at: '2027-01-02T00:00:00Z',
            phase: 'upcoming',
            venue: { id: 1, name: 'Starlight Hall', city: 'Mumbai', address: '1 Marine Dr' },
            organizer: { id: 5, organization_name: 'Pulse Live', username: 'pulse', verified: true },
            ticket_tiers: [{ id: 1, name: 'GA', price: '500.00' }],
            seat_stats: { total: 100, sold: 40, held: 5, available: 55 },
            booking_stats: { total: 20, confirmed: 18, cancelled: 2, revenue: '20000.00' },
            staff_count: 2,
          },
        ],
      },
    } as any)
    vi.mocked(api.adminEventDetail).mockResolvedValue({
      data: {
        id: 10,
        name: 'Indie Music Night',
        description: 'Live indie bands',
        starts_at: '2027-05-15T18:00:00Z',
        ends_at: '2027-05-15T22:00:00Z',
        created_at: '2027-01-02T00:00:00Z',
        updated_at: '2027-01-03T00:00:00Z',
        venue: { id: 1, name: 'Starlight Hall', city: 'Mumbai', address: '1 Marine Dr' },
        organizer: {
          id: 5,
          organization_name: 'Pulse Live',
          bio: 'Concerts across India',
          verified: true,
          username: 'pulse',
          email: 'pulse@example.com',
        },
        seat_stats: { total: 100, sold: 40, held: 5, available: 55 },
        revenue: '20000.00',
        ticket_tiers: [{ id: 1, name: 'GA', price: '500.00', total_seats: 100, sold_seats: 40 }],
        ticket_stats: { total: 40, issued: 38, used: 2, cancelled: 0 },
        scan_stats: { total: 3, valid: 2, duplicate: 1, invalid: 0 },
        staff_assignments: [
          {
            id: 77,
            user_id: 3,
            username: 'gate_bob',
            email: 'bob@example.com',
            role: 'gate_staff',
            role_display: 'Gate/Entry Staff',
            status: 'active',
            status_display: 'Active',
            accepted_at: '2027-01-02T00:00:00Z',
            created_at: '2027-01-02T00:00:00Z',
          },
        ],
        recent_bookings: [
          {
            id: 501,
            customer_username: 'alice',
            customer_email: 'alice@example.com',
            status: 'confirmed',
            status_display: 'Confirmed',
            total_amount: '500.00',
            seats: ['A1'],
            created_at: '2027-01-04T00:00:00Z',
          },
        ],
      },
    } as any)
    vi.mocked(api.adminAllBookings).mockResolvedValue({
      data: {
        count: 1,
        next: null,
        previous: null,
        results: [
          {
            id: 501,
            status: 'confirmed',
            status_display: 'Confirmed',
            total_amount: '500.00',
            created_at: '2027-01-04T00:00:00Z',
            updated_at: '2027-01-04T00:00:00Z',
            customer: { id: 2, username: 'alice', email: 'alice@example.com' },
            event: { id: 10, name: 'Indie Music Night', starts_at: '2027-05-15T18:00:00Z', venue_name: 'Starlight Hall' },
            items: [{ id: 1, seat: 'A1', tier_name: 'GA', price: '500.00' }],
            payment_status: 'succeeded',
            cancellation: null,
            refund_status: null,
          },
        ],
      },
    } as any)
    vi.mocked(api.adminAllTickets).mockResolvedValue({
      data: {
        count: 1,
        next: null,
        previous: null,
        results: [
          {
            id: 900,
            ticket_number: 'TKT-900-ABC',
            status: 'issued',
            status_display: 'Issued',
            issued_at: '2027-01-04T00:00:00Z',
            used_at: null,
            booking_id: 501,
            booking_status: 'confirmed',
            customer_username: 'alice',
            customer_email: 'alice@example.com',
            event_id: 10,
            event_name: 'Indie Music Night',
            venue_name: 'Starlight Hall',
            seat_row: 'A',
            seat_number: 1,
            tier_name: 'GA',
            price: '500.00',
          },
        ],
      },
    } as any)
    vi.mocked(api.adminStaffAssignments).mockResolvedValue({
      data: {
        results: [
          {
            id: 77,
            event_id: 10,
            event_name: 'Indie Music Night',
            user_id: 3,
            username: 'gate_bob',
            email: 'bob@example.com',
            role: 'gate_staff',
            role_display: 'Gate/Entry Staff',
            status: 'active',
            status_display: 'Active',
            invited_by: 'superadmin',
            accepted_at: '2027-01-02T00:00:00Z',
            revoked_at: null,
            created_at: '2027-01-02T00:00:00Z',
          },
        ],
      },
    } as any)
    vi.mocked(api.adminAssignStaff).mockResolvedValue({ data: { id: 78 } } as any)
    vi.mocked(api.adminRevokeStaffAssignment).mockResolvedValue({ data: {} } as any)
    vi.mocked(api.adminAuditLog).mockResolvedValue({
      data: {
        count: 1,
        results: [
          {
            id: 1,
            action: 'role_promoted_organizer',
            actor: 'superadmin',
            target_type: 'user',
            target_id: 2,
            metadata: { username: 'alice', new_role: 'organizer' },
            timestamp: '2027-01-04T10:00:00Z',
          },
        ],
      },
    } as any)
  })

  it('denies non-admin users from viewing the admin dashboard', async () => {
    vi.mocked(api.currentUser).mockResolvedValue({
      data: { id: 2, username: 'alice', email: 'alice@example.com', role: 'customer' },
    } as any)

    renderAdminDashboard()
    await waitFor(() => {
      expect(screen.getByText('Access Denied')).toBeInTheDocument()
    })
  })

  it('allows admin to grant permissions (update user role) and inspect all events, bookings, tickets, staff, and audit logs', async () => {
    const user = userEvent.setup()
    renderAdminDashboard()

    await waitFor(() => {
      expect(screen.getByText('Admin Dashboard')).toBeInTheDocument()
    })

    // 1. Grant permission via Users & Roles tab
    await user.click(screen.getByRole('button', { name: /Users & Roles/i }))
    await waitFor(() => {
      expect(screen.getByText('alice')).toBeInTheDocument()
    })

    const changeRoleButtons = screen.getAllByRole('button', { name: /Change Role/i })
    await user.click(changeRoleButtons[0])
    await user.click(screen.getByRole('button', { name: 'organizer' }))

    await waitFor(() => {
      expect(api.updateUserRole).toHaveBeenCalledWith(2, 'organizer', '')
    })

    // 2. All Events tab + Full Event Detail modal
    await user.click(screen.getByRole('button', { name: /All Events/i }))
    await waitFor(() => {
      expect(screen.getByText('Indie Music Night')).toBeInTheDocument()
    })

    await user.click(screen.getByRole('button', { name: /Inspect/i }))
    await waitFor(() => {
      expect(api.adminEventDetail).toHaveBeenCalledWith(10)
      expect(screen.getByRole('dialog', { name: 'Event full details' })).toBeInTheDocument()
      expect(screen.getByText('Live indie bands')).toBeInTheDocument()
    })
    await user.click(screen.getByRole('button', { name: 'Close event details' }))

    // 3. All Bookings tab
    await user.click(screen.getByRole('button', { name: /All Bookings/i }))
    await waitFor(() => {
      expect(screen.getByText('#501')).toBeInTheDocument()
    })

    // 4. All Tickets tab
    await user.click(screen.getByRole('button', { name: /All Tickets/i }))
    await waitFor(() => {
      expect(screen.getByText('TKT-900-ABC')).toBeInTheDocument()
    })

    // 5. Staff Assignments tab (assign + revoke)
    await user.click(screen.getByRole('button', { name: /Staff Assignments/i }))
    await waitFor(() => {
      expect(screen.getByText('gate_bob')).toBeInTheDocument()
    })
    await user.selectOptions(screen.getByLabelText('Select staff user'), '3')
    await user.selectOptions(screen.getByLabelText('Select event'), '10')
    await user.click(screen.getByRole('button', { name: 'Assign Staff' }))
    await waitFor(() => {
      expect(api.adminAssignStaff).toHaveBeenCalledWith({
        user_id: 3,
        event_id: 10,
        role: 'gate_staff',
      })
    })
    await user.click(screen.getByRole('button', { name: 'Revoke' }))
    await waitFor(() => {
      expect(api.adminRevokeStaffAssignment).toHaveBeenCalledWith(77)
    })

    // 6. Audit Log tab
    await user.click(screen.getByRole('button', { name: /Audit Log/i }))
    await waitFor(() => {
      expect(screen.getByText(/role promoted organizer/i)).toBeInTheDocument()
    })
  })
})
