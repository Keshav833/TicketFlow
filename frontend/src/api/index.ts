import type { AxiosRequestConfig } from 'axios'
import { apiClient } from './client'
import type {
  Booking,
  CustomerTicket,
  EventRecord,
  EventSeat,
  OrganizerApplication,
  Paginated,
  PaymentOrder,
  PaymentVerification,
  TokenPair,
  User,
  Venue,
  VenueSpace,
  VenueSeat,
} from '../types'

export interface EventQuery {
  page?: number
  search?: string
  venue?: number
  starts_after?: string
  starts_before?: string
  ordering?: 'starts_at' | '-starts_at' | 'name' | '-name'
}

export const api = {
  // Direct client pass-throughs for custom endpoint calls
  get: <T = any>(url: string, config?: AxiosRequestConfig) => apiClient.get<T>(url, config),
  post: <T = any>(url: string, data?: any, config?: AxiosRequestConfig) => apiClient.post<T>(url, data, config),
  patch: <T = any>(url: string, data?: any, config?: AxiosRequestConfig) => apiClient.patch<T>(url, data, config),
  delete: <T = any>(url: string, config?: AxiosRequestConfig) => apiClient.delete<T>(url, config),

  login: (email: string, password: string) =>
    apiClient.post<TokenPair>('/auth/token/', { email, password }),
  register: (data: { username: string; email: string; password: string }) =>
    apiClient.post<User>('/auth/register/', data),
  currentUser: () => apiClient.get<User>('/auth/me/'),
  listEvents: (params: EventQuery, config?: AxiosRequestConfig) =>
    apiClient.get<Paginated<EventRecord>>('/events/', { ...config, params }),
  event: (id: number, config?: AxiosRequestConfig) =>
    apiClient.get<EventRecord>(`/events/${id}/`, config),
  listVenues: (config?: AxiosRequestConfig) =>
    apiClient.get<Paginated<Venue>>('/venues/', config),
  venue: (id: number, config?: AxiosRequestConfig) =>
    apiClient.get<Venue>(`/venues/${id}/`, config),
  listVenueSpaces: (venueId: number, config?: AxiosRequestConfig) =>
    apiClient.get<Paginated<VenueSpace> | VenueSpace[]>('/venue-spaces/', {
      ...config,
      params: { venue: venueId, ...(config?.params || {}) },
    }),
  listVenueSeats: (venueId: number, spaceId?: number, config?: AxiosRequestConfig) =>
    apiClient.get<Paginated<VenueSeat> | VenueSeat[]>(`/venues/${venueId}/seats/`, {
      ...config,
      params: { ...(spaceId ? { space: spaceId } : {}), ...(config?.params || {}) },
    }),
  eventSeats: (eventId: number, page: number, config?: AxiosRequestConfig) =>
    apiClient.get<Paginated<EventSeat>>(`/events/${eventId}/seats/`, {
      ...config,
      params: { page },
    }),
  createHold: (eventId: number, eventSeatIds: number[]) =>
    apiClient.post<Booking>('/bookings/holds/', {
      event_id: eventId,
      event_seat_ids: eventSeatIds,
    }),
  createSessionHold: (sessionId: number, sessionSeatIds: number[]) =>
    apiClient.post<Booking>('/bookings/session-holds/', {
      session_id: sessionId,
      session_seat_ids: sessionSeatIds,
    }),
  bookings: (config?: AxiosRequestConfig) =>
    apiClient.get<Paginated<Booking>>('/bookings/', config),
  booking: (id: number, config?: AxiosRequestConfig) => {
    if (!Number.isInteger(id) || id < 1) {
      return Promise.reject(new Error('Invalid booking reference.'))
    }
    return apiClient.get<Booking>(`/bookings/${id}/`, config)
  },
  cancelBooking: (id: number, reason = '') => {
    if (!Number.isInteger(id) || id < 1) {
      return Promise.reject(new Error('Invalid booking reference.'))
    }
    return apiClient.post<Booking>(`/bookings/${id}/cancel/`, { reason })
  },
  createPaymentOrder: (bookingId: number) =>
    apiClient.post<PaymentOrder>('/bookings/payments/create-order/', {
      booking_id: bookingId,
    }),
  verifyPayment: (payload: {
    booking_id: number
    razorpay_order_id: string
    razorpay_payment_id: string
    razorpay_signature: string
  }) =>
    apiClient.post<PaymentVerification>('/bookings/payments/verify/', payload),
  tickets: (config?: AxiosRequestConfig) =>
    apiClient.get<Paginated<CustomerTicket>>('/tickets/', config),
  ticket: (id: number, config?: AxiosRequestConfig) => {
    if (!Number.isInteger(id) || id < 1) {
      return Promise.reject(new Error('Invalid ticket reference.'))
    }
    return apiClient.get<CustomerTicket>(`/tickets/${id}/`, config)
  },
  ticketQr: (id: number, config?: AxiosRequestConfig) => {
    if (!Number.isInteger(id) || id < 1) {
      return Promise.reject(new Error('Invalid ticket reference.'))
    }
    return apiClient.get<Blob>(`/tickets/${id}/qr/`, {
      ...config,
      responseType: 'blob',
    })
  },
  downloadTicket: (id: number, config?: AxiosRequestConfig) => {
    if (!Number.isInteger(id) || id < 1) {
      return Promise.reject(new Error('Invalid ticket reference.'))
    }
    return apiClient.get<Blob>(`/tickets/${id}/download/`, {
      ...config,
      responseType: 'blob',
    })
  },

  // Organizer endpoints
  applyOrganizer: (data: { organization_name: string; phone?: string; description?: string }) =>
    apiClient.post<OrganizerApplication>('/organizer/apply/', data),
  getOrganizerApplication: () =>
    apiClient.get<OrganizerApplication | null>('/organizer/apply/'),
  organizerStats: () =>
    apiClient.get('/organizer/dashboard/stats/'),
  organizerEvents: () =>
    apiClient.get('/organizer/events/'),
  organizerEvent: (eventId: number) =>
    apiClient.get(`/organizer/events/${eventId}/`),
  eventSessions: (eventId: number) =>
    apiClient.get(`/events/${eventId}/sessions/`),
  eventDashboardStats: (eventId: number) =>
    apiClient.get(`/organizer/events/${eventId}/dashboard/stats/`),
  eventBuyers: (eventId: number, params?: { search?: string; session?: number; payment_status?: string; booking_date_from?: string; booking_date_to?: string; check_in_status?: string; page?: number; page_size?: number; export?: string }) =>
    apiClient.get(`/organizer/events/${eventId}/buyers/`, { params }),
  eventBuyerDetail: (eventId: number, buyerId: number) =>
    apiClient.get(`/organizer/events/${eventId}/buyers/${buyerId}/`),
  eventAttendees: (eventId: number, params?: { search?: string; session?: number; check_in_status?: string; page?: number; page_size?: number }) =>
    apiClient.get(`/organizer/events/${eventId}/attendees/`, { params }),
  createOrganizerEvent: (data: any) =>
    apiClient.post('/organizer/events/create/', data),
  listOrganizerVenues: () =>
    apiClient.get<Paginated<Venue> | Venue[]>('/organizer/venues/'),
  createOrganizerVenue: (data: { name: string; address: string; city: string }) =>
    apiClient.post<Venue>('/organizer/venues/', data),
  updateOrganizerVenue: (venueId: number, data: Partial<{ name: string; address: string; city: string }>) =>
    apiClient.patch<Venue>(`/organizer/venues/${venueId}/`, data),
  createOrganizerVenueSpace: (venueId: number, data: { name: string; capacity: number; is_active?: boolean }) =>
    apiClient.post<VenueSpace>(`/organizer/venues/${venueId}/spaces/`, data),
  updateOrganizerVenueSpace: (venueId: number, spaceId: number, data: Partial<{ name: string; capacity: number; is_active: boolean }>) =>
    apiClient.patch<VenueSpace>(`/organizer/venues/${venueId}/spaces/${spaceId}/`, data),
  generateSpaceSeats: (
    venueId: number,
    spaceId: number,
    data: { rows: number; seats_per_row: number; start_row?: string; start_number?: number; category?: string }
  ) =>
    apiClient.post<{ created_count: number; total_space_seats: number }>(
      `/organizer/venues/${venueId}/spaces/${spaceId}/generate-seats/`,
      data
    ),
  assignSpaceSeatCategory: (
    venueId: number,
    spaceId: number,
    data: { seat_ids: number[]; category: string }
  ) =>
    apiClient.patch<{ updated_count: number; category: string }>(
      `/organizer/venues/${venueId}/spaces/${spaceId}/seats/category/`,
      data
    ),
  checkVenueSpaceAvailability: (venueId: number, startsAt: string, endsAt: string) =>
    apiClient.get<
      Array<{
        id: number
        name: string
        capacity: number
        is_available: boolean
        conflicts: Array<{
          session_id: number
          event_id: number
          event_name: string
          starts_at: string
          ends_at: string
          status: string
        }>
      }>
    >('/organizer/venue-spaces/availability/', {
      params: { venue_id: venueId, starts_at: startsAt, ends_at: endsAt },
    }),

  // Admin endpoints
  adminStats: () =>
    apiClient.get('/admin/dashboard/stats/'),
  adminSystemHealth: () =>
    apiClient.get('/admin/system/health/'),
  adminUsers: (params?: Record<string, any>) =>
    apiClient.get('/admin/users/', { params }),
  updateUserRole: (userId: number, role: string, reason = '') =>
    apiClient.patch(`/admin/users/${userId}/role/`, { role, reason }),
  adminPaymentAnalytics: (days = 30) =>
    apiClient.get('/admin/analytics/payments/', { params: { days } }),
  adminRefundTracking: (params?: Record<string, any>) =>
    apiClient.get('/admin/tracking/refunds/', { params }),
  adminOrganizerApplications: (params?: Record<string, any>) =>
    apiClient.get<Paginated<OrganizerApplication> | OrganizerApplication[]>('/admin/organizer-applications/', { params }),
  approveOrganizerApplication: (appId: number, review_note = '') =>
    apiClient.post(`/admin/organizer-applications/${appId}/approve/`, { review_note }),
  rejectOrganizerApplication: (appId: number, review_note: string) =>
    apiClient.post(`/admin/organizer-applications/${appId}/reject/`, { review_note }),
  adminAllEvents: (params?: Record<string, any>) =>
    apiClient.get('/admin/events/', { params }),
  adminEventDetail: (eventId: number) =>
    apiClient.get(`/admin/events/${eventId}/`),
  adminAllBookings: (params?: Record<string, any>) =>
    apiClient.get('/admin/bookings/', { params }),
  adminAllTickets: (params?: Record<string, any>) =>
    apiClient.get('/admin/tickets/', { params }),
  adminAuditLog: (params?: Record<string, any>) =>
    apiClient.get('/admin/audit-log/', { params }),
  adminStaffAssignments: (params?: Record<string, any>) =>
    apiClient.get('/admin/staff-assignments/', { params }),
  adminAssignStaff: (payload: { user_id: number; event_id: number; role?: string }) =>
    apiClient.post('/admin/staff-assignments/', payload),
  adminRevokeStaffAssignment: (assignmentId: number) =>
    apiClient.delete(`/admin/staff-assignments/${assignmentId}/`),
  adminUpdateRefundStatus: (refundId: number, status: string, reason = '') =>
    apiClient.post(`/admin/refunds/${refundId}/update/`, { status, reason }),

  // Staff endpoints
  checkInTicket: (token: string) =>
    apiClient.post('/bookings/tickets/check-in/', { token }),
}
