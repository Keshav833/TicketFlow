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
