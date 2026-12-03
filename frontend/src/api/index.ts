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
  bookings: (config?: AxiosRequestConfig) =>
    apiClient.get<Paginated<Booking>>('/bookings/', config),
  booking: (id: number, config?: AxiosRequestConfig) =>
    apiClient.get<Booking>(`/bookings/${id}/`, config),
  cancelBooking: (id: number, reason = '') =>
    apiClient.post<Booking>(`/bookings/${id}/cancel/`, { reason }),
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
  ticket: (id: number, config?: AxiosRequestConfig) =>
    apiClient.get<CustomerTicket>(`/tickets/${id}/`, config),
  ticketQr: (id: number, config?: AxiosRequestConfig) =>
    apiClient.get<Blob>(`/tickets/${id}/qr/`, {
      ...config,
      responseType: 'blob',
    }),
  downloadTicket: (id: number, config?: AxiosRequestConfig) =>
    apiClient.get<Blob>(`/tickets/${id}/download/`, {
      ...config,
      responseType: 'blob',
    }),

  // Organizer endpoints
  applyOrganizer: (data: { organization_name: string; phone?: string; description?: string }) =>
    apiClient.post<OrganizerApplication>('/organizer/apply/', data),
  getOrganizerApplication: () =>
    apiClient.get<OrganizerApplication | null>('/organizer/apply/'),
  organizerStats: () =>
    apiClient.get('/organizer/dashboard/stats/'),
  organizerEvents: () =>
    apiClient.get('/organizer/events/'),
  createOrganizerEvent: (data: any) =>
    apiClient.post('/organizer/events/create/', data),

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
