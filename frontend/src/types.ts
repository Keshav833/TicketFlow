export interface EventRecord {
  id: number
  name: string
  venue_id?: number
  venue_name: string
  description: string
  starts_at: string
  ends_at: string
}

export interface Venue {
  id: number
  name: string
  address: string
  city: string
  seat_count?: number
  space_count?: number
}

export interface VenueSpace {
  id: number
  venue: number
  name: string
  capacity: number
  is_active: boolean
}

export interface VenueSeat {
  id: number
  venue: number
  space: number | null
  row: string
  number: number
  category?: string
}

export interface EventSeat {
  id: number
  event: number
  seat: number
  seat_row: string
  seat_number: number
  ticket_tier: number
  ticket_tier_name: string
  category?: string
  price: string
  availability_status: 'available' | 'held' | 'sold'
  session_id?: number
}

export interface BookingItem {
  id: number
  event_seat: number
  event_id: number
  event_name: string
  seat_row: string
  seat_number: number
  price: string
}

export type BookingStatus =
  | 'held'
  | 'payment_pending'
  | 'confirmed'
  | 'refund_pending'
  | 'expired'
  | 'cancelled'
  | 'refunded'

export interface BookingCancellation {
  initiator_type: 'customer' | 'staff' | 'system' | 'event_cancelled'
  reason: string
  refund_eligible: boolean
  refund_amount: string
  created_at: string
}

export type RefundStatus = 'pending' | 'submitted' | 'processed' | 'failed'

export interface Refund {
  id: number
  amount: string
  currency: string
  status: RefundStatus
  provider_status: string
  requested_at: string
  submitted_at: string | null
  processed_at: string | null
  failed_at: string | null
}

export interface Booking {
  id: number
  booking_id?: number
  status: BookingStatus
  total_amount: string
  created_at: string
  updated_at: string
  hold_expires_at: string | null
  items: BookingItem[]
  cancellation?: BookingCancellation | null
  refunds: Refund[]
}

export type TicketStatus = 'issued' | 'used' | 'cancelled'

export interface CustomerTicket {
  id: number
  ticket_number: string
  status: TicketStatus
  issued_at: string
  used_at: string | null
  booking_id: number
  booking_status: BookingStatus
  price: string
  event_id: number
  event_name: string
  event_starts_at: string
  event_ends_at: string
  venue_name: string
  venue_city: string
  seat_row: string
  seat_number: number
  tier_name: string
  qr_available: boolean
  qr_code_available?: boolean
  qr_code_url?: string | null
}

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface User {
  id: number
  username: string
  email: string
  role?: 'admin' | 'organizer' | 'staff' | 'customer'
}

export interface TokenPair {
  access: string
  refresh: string
}

export interface PaymentOrder {
  booking_id: number
  payment_id: number
  razorpay_order_id: string
  razorpay_key_id: string
  amount: number
  currency: string
}

export interface PaymentVerification {
  detail: string
  booking_id: number
  payment_id: number
  payment_status: string
  booking_status: BookingStatus
}

export type ApplicationStatus = 'pending' | 'approved' | 'rejected'

export interface OrganizerApplication {
  id: number
  user: number
  username: string
  user_email: string
  organization_name: string
  phone: string
  description: string
  status: ApplicationStatus
  reviewed_by: number | null
  reviewed_by_username: string | null
  review_note: string
  reviewed_at: string | null
  created_at: string
}
