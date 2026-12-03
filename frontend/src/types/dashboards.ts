/**
 * Type definitions for Phase 4 dashboard features
 */

// Admin Dashboard Types
export interface AdminUser {
  id: number
  username: string
  email: string
  role: 'admin' | 'organizer' | 'staff' | 'customer'
  role_display: string
  first_name: string
  last_name: string
  is_active: boolean
  date_joined: string
  last_login: string | null
  total_bookings: number
  total_events_organized: number
  total_staff_assignments: number
  audit_actions: number
}

export interface PaymentSummary {
  total_revenue: string
  pending_amount: string
  failed_amount: string
  total_transactions: number
  successful_transactions: number
  failed_transactions: number
}

export interface PaymentAnalytics {
  time_period_days: number
  summary: PaymentSummary
  by_status: Array<{ status: string; count: number; total: string }>
  by_provider: Array<{ provider: string; count: number; total: string }>
  daily_revenue: Array<{ date: string; count: number; total: string }>
}

export interface RefundSummary {
  total_refunds: number
  pending_refunds: number
  approved_refunds: number
  completed_refunds: number
  failed_refunds: number
  total_amount: string
  pending_amount: string
}

export interface RefundRecord {
  id: number
  booking_id: number
  customer: string
  amount: string
  status: 'pending' | 'approved' | 'completed' | 'failed'
  status_display: string
  reason: string
  initiated_by: string | null
  created_at: string
  processed_at: string | null
  failed_reason: string | null
}

export interface RefundTracking {
  summary: RefundSummary
  refunds: RefundRecord[]
}

export interface SystemHealth {
  timestamp: string
  users: {
    total: number
    by_role: Record<string, number>
    new_30d: number
    active_7d: number
  }
  events: {
    total: number
    published: number
    cancelled: number
    upcoming: number
    past: number
    created_30d: number
  }
  bookings: {
    total: number
    by_status: Record<string, number>
    created_30d: number
    revenue_30d: string
  }
  organizers: {
    total: number
    verified: number
    unverified: number
  }
  staff: {
    total: number
    active_assignments: number
  }
  audit: {
    recent_actions_7d: Array<{ action: string; count: number }>
  }
}

// Organizer Dashboard Types
export interface OrganizerEvent {
  id: number
  name: string
  venue: number
  venue_name: string
  status: 'draft' | 'published' | 'cancelled'
  starts_at: string
  ends_at: string
  total_seats: number
  available_seats: number
  held_seats: number
  sold_seats: number
  cancelled_seats: number
  created_at: string
}

export interface OrganizerDashboardStats {
  total_events: number
  upcoming_events: number
  past_events: number
  cancelled_events: number
  total_bookings: number
  total_revenue: string
  pending_amount: string
  total_tickets_sold: number
  total_seats_available: number
  total_seats_held: number
  total_seats_sold: number
  total_seats_cancelled: number
}

// Staff Scanner Types
export interface QRScanResult {
  id: number
  ticket_number: string
  event_id: number
  event_name: string
  customer_name: string
  seat_row: string
  seat_number: number
  status: 'issued' | 'used' | 'cancelled'
  issued_at: string
  used_at: string | null
  tier_name: string
}

export interface CheckInResult {
  success: boolean
  message: string
  ticket?: QRScanResult
  error?: string
}

// Dashboard Filter Types
export interface DateRangeFilter {
  start_date?: string
  end_date?: string
  days?: number // shortcuts like 7, 30, 90
}

export interface PaginationParams {
  page?: number
  page_size?: number
  search?: string
  ordering?: string
  status?: string
}

export interface AdminEventSummary {
  id: number
  name: string
  description: string
  starts_at: string
  ends_at: string
  created_at: string
  phase: 'upcoming' | 'ongoing' | 'past'
  venue: {
    id: number
    name: string
    city: string
    address: string
  }
  organizer: {
    id: number
    organization_name: string
    username: string
    verified: boolean
  } | null
  ticket_tiers: Array<{
    id: number
    name: string
    price: string
  }>
  seat_stats: {
    total: number
    sold: number
    held: number
    available: number
  }
  booking_stats: {
    total: number
    confirmed: number
    cancelled: number
    revenue: string
  }
  staff_count: number
}

export interface AdminEventDetail extends Omit<AdminEventSummary, 'phase' | 'ticket_tiers' | 'booking_stats' | 'staff_count'> {
  updated_at: string
  organizer: {
    id: number
    organization_name: string
    bio: string
    verified: boolean
    username: string
    email: string
  } | null
  revenue: string
  ticket_tiers: Array<{
    id: number
    name: string
    price: string
    total_seats: number
    sold_seats: number
  }>
  ticket_stats: {
    total: number
    issued: number
    used: number
    cancelled: number
  }
  scan_stats: {
    total: number
    valid: number
    duplicate: number
    invalid: number
  }
  staff_assignments: Array<{
    id: number
    user_id: number | null
    username: string | null
    email: string
    role: string
    role_display: string
    status: string
    status_display: string
    accepted_at: string | null
    created_at: string
  }>
  recent_bookings: Array<{
    id: number
    customer_username: string
    customer_email: string
    status: string
    status_display: string
    total_amount: string
    seats: string[]
    created_at: string
  }>
}

export interface AdminBookingRecord {
  id: number
  status: string
  status_display: string
  total_amount: string
  created_at: string
  updated_at: string
  customer: {
    id: number
    username: string
    email: string
  }
  event: {
    id: number
    name: string
    starts_at: string
    venue_name: string
  } | null
  items: Array<{
    id: number
    seat: string
    tier_name: string
    price: string
  }>
  payment_status: string | null
  cancellation: {
    initiator_type: string
    reason: string
    refund_eligible: boolean
    refund_amount: string
    created_at: string
  } | null
  refund_status: string | null
}

export interface AdminTicketRecord {
  id: number
  ticket_number: string
  status: 'issued' | 'used' | 'cancelled'
  status_display: string
  issued_at: string
  used_at: string | null
  booking_id: number
  booking_status: string
  customer_username: string
  customer_email: string
  event_id: number
  event_name: string
  venue_name: string
  seat_row: string
  seat_number: number
  tier_name: string
  price: string
}

export interface AdminStaffAssignmentRecord {
  id: number
  event_id: number
  event_name: string
  user_id: number | null
  username: string | null
  email: string
  role: 'gate_staff' | 'event_organizer'
  role_display: string
  status: 'invited' | 'active' | 'revoked'
  status_display: string
  invited_by: string | null
  accepted_at: string | null
  revoked_at: string | null
  created_at: string
}

export interface AdminAuditLogEntry {
  id: number
  action: string
  actor: string
  target_type: string
  target_id: number
  metadata: Record<string, any>
  timestamp: string
}
