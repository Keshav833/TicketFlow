export function parsePositiveInt(value: unknown): number | null {
  if (typeof value === 'number' && Number.isInteger(value) && value >= 1) {
    return value
  }
  if (typeof value === 'string' && value.trim() !== '') {
    const parsed = Number(value)
    if (Number.isInteger(parsed) && parsed >= 1) return parsed
  }
  return null
}

export function resolveBookingId(booking: { id?: unknown; booking_id?: unknown } | null | undefined): number | null {
  return parsePositiveInt(booking?.id) ?? parsePositiveInt(booking?.booking_id)
}
