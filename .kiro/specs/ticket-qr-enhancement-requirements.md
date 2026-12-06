# Requirements Document

## Introduction

### Purpose
This document specifies the requirements for enhancing the TicketFlow ticket display and PDF download functionality to include QR codes, professional formatting, and responsive design for both mobile and desktop users.

### Scope
This enhancement covers:
- Adding QR code display to ticket detail pages
- Improving PDF ticket generation with embedded QR codes and branding
- Implementing responsive design for mobile and desktop
- Maintaining backward compatibility with existing ticket functionality

### Background
Currently, customers can view their confirmed tickets and download basic PDF files. However, the experience has several limitations:
- QR codes are generated but not displayed with ticket details
- PDF downloads are plain text without QR codes or proper formatting
- No consideration for mobile vs desktop viewing experiences
- Missing branding and professional appearance

This enhancement addresses these gaps to provide a complete, professional ticket experience.

---

## Requirements

### User Stories

#### US-1: View QR Code on Ticket Detail Page
**As a** customer  
**I want to** see my ticket QR code displayed on the ticket detail page  
**So that I can** show it at the event entrance without downloading anything

**Acceptance Criteria:**
- QR code is displayed prominently on ticket detail page
- QR code is large enough to scan on mobile (minimum 200x200px)
- QR code loads automatically when ticket page loads
- Loading state shown while QR code is being fetched
- Error message displayed if QR code cannot be loaded
- Functionality works on both mobile and desktop browsers

---

#### US-2: Download Professional Ticket PDF
**As a** customer  
**I want to** download a well-formatted PDF ticket with embedded QR code  
**So that I can** print it or save it offline for event entry

**Acceptance Criteria:**
- PDF includes embedded QR code image (not requiring separate download)
- PDF has clean, professional layout with proper alignment
- PDF includes TicketFlow branding (logo/name at top)
- PDF contains all essential information:
  - Ticket number and booking reference
  - Event name, date, and time
  - Venue name and location  
  - Seat information (section, row, number)
  - Ticket tier/category
  - Price paid
  - Customer name (optional)
- PDF is printable on standard A4/Letter paper
- QR code remains scannable when printed
- File size is reasonable (<500KB per ticket)
- Download works on mobile and desktop

---

#### US-3: Responsive Ticket Display
**As a** customer  
**I want** the ticket page to work well on both mobile and desktop devices  
**So that I can** access my tickets from any device conveniently

**Acceptance Criteria:**
- Mobile view: QR code displayed prominently at top, details stacked vertically below
- Desktop view: Balanced two-column layout (QR code left, details right)
- Touch-friendly buttons on mobile (minimum 44x44px tap targets)
- Text is readable without zooming on mobile devices
- Images scale properly on all screen sizes
- Download PDF button easily accessible on mobile
- Supports both portrait and landscape orientations on mobile

---

### Functional Requirements

#### FR-1: Backend API Enhancements

**FR-1.1: Enhance Ticket Serializer**
- Add `qr_code_url` field to `CustomerTicketSerializer` returning absolute URL
- Include `qr_code_available` boolean field for quick availability check  
- Maintain backward compatibility with existing API clients
- URL format: `/api/tickets/{id}/qr/`

**FR-1.2: Enhanced PDF Generation**
- Replace basic `_simple_pdf()` function with ReportLab-based generation
- Generate PDF with:
  - Header section with TicketFlow branding
  - Embedded QR code image (200x200px minimum, high DPI for printing)
  - Structured sections with clear visual hierarchy
  - Event details section (name, date, time, venue)
  - Ticket details section (number, seat, tier, price)
  - Footer with support contact information
- Support both EventSeat and SessionSeat booking types
- Optimize PDF size (compress images, efficient PDF structure)
- Handle missing QR codes gracefully with fallback

**FR-1.3: QR Code Generation**
- Ensure QR codes are generated for all confirmed bookings
- QR code size: 200x200px minimum for scanability
- Use high error correction level for print durability
- Store as PNG format in media storage

---

#### FR-2: Frontend Enhancements

**FR-2.1: Ticket Detail Page**
- Fetch ticket details including QR code URL from API
- Display QR code image with loading state
- Show error message if QR load fails with retry option
- Implement responsive layout:
  - **Mobile (<768px):** Vertical stack layout
  - **Desktop (=768px):** Two-column layout
- Add prominent "Download PDF" button with icon
- Display all ticket information in structured format
- Handle error states gracefully (network errors, unauthorized)

**FR-2.2: Responsive Design Implementation**
- Use CSS Grid/Flexbox for flexible layouts
- Implement breakpoints:
  - Mobile: 0-767px
  - Tablet: 768px-1023px
  - Desktop: 1024px+
- Ensure touch targets =44x44px on mobile
- Use relative units (rem, em, %) for scalability
- Test on multiple devices and screen sizes
- Support high-DPI displays (Retina, etc.)

---

### Non-Functional Requirements

#### NFR-1: Performance
- QR code endpoint response time: <500ms (p95)
- PDF generation completion time: <2 seconds (p95)
- Implement HTTP caching headers for QR images
- Optimize image delivery (compression, appropriate formats)
- API endpoints handle concurrent requests efficiently

#### NFR-2: Security
- QR code and PDF downloads require authentication
- Verify user owns ticket before allowing access
- Ticket verification tokens remain secure (UUID or signed JWT)
- Implement rate limiting to prevent abuse:
  - QR endpoint: 100 requests/hour per user
  - PDF endpoint: 50 downloads/hour per user
- No sensitive data leaked in URLs or error messages

#### NFR-3: Compatibility
- Support modern browsers (last 2 versions):
  - Chrome, Firefox, Safari, Edge
- Mobile browsers:
  - iOS Safari 13+
  - Chrome for Android
- PDF readable in common viewers:
  - Adobe Reader, Preview (macOS), Chrome PDF viewer
- QR codes scannable by standard QR scanner apps

#### NFR-4: Accessibility
- QR code image has descriptive alt text
- PDF download button has clear label
- Color contrast meets WCAG 2.1 AA standards (4.5:1 for text)
- Keyboard navigation works for all interactive elements
- Screen reader friendly (semantic HTML, ARIA labels)

---

## Technical Specifications

### Dependencies
- **ReportLab** - Python PDF generation library with image support
- **Pillow (PIL)** - Image processing for QR code manipulation
- **qrcode** - Existing QR code generation (already installed)

### API Endpoints

#### GET /api/tickets/{id}/
**Changes:** Add `qr_code_url` field to response
```json
{
  "id": 123,
  "ticket_number": "TKT-123-456",
  "qr_code_url": "https://api.ticketflow.com/api/tickets/123/qr/",
  "qr_code_available": true,
  ...existing fields...
}
```

#### GET /api/tickets/{id}/qr/
**Existing endpoint - no changes**
Returns PNG image of QR code

#### GET /api/tickets/{id}/download/
**Changes:** Enhanced PDF generation
Returns improved PDF with embedded QR code and professional layout

### Database Schema
No database changes required. All data exists in:
- `Ticket` model
- `BookingItem` model  
- `Event` and `Venue` models

---

## Constraints & Assumptions

### Constraints
- Must maintain backward compatibility with existing mobile apps
- PDF file size must remain under 500KB
- Cannot use external PDF generation services (must be self-hosted)
- Must work without JavaScript enabled (PDF download)

### Assumptions
- Users have modern devices with QR scanning capability
- Users have stable internet connection for QR code loading
- Printer DPI is 300+ for scannable printed QR codes
- TicketFlow branding assets (logo) are available

---

## Out of Scope

The following features are explicitly excluded from this enhancement:
- Apple Wallet / Google Pay integration
- Automated email delivery of tickets
- Ticket transfer functionality between users
- Multiple ticket format options (e.g., SVG, HTML)
- Animated or time-based dynamic QR codes
- Real-time ticket updates after PDF generation
- Social media sharing features
- Ticket bundling (multiple tickets in one PDF)

---

## Success Criteria

### Quantitative Metrics
- 90%+ of users successfully download PDF tickets without errors
- 95%+ of printed QR codes scan successfully at events
- 70%+ of ticket views occur from mobile devices
- Average PDF generation time < 1.5 seconds
- Error rate < 1% for QR/PDF API requests
- Page load time increase < 200ms with QR code

### Qualitative Metrics
- Positive user feedback on ticket appearance
- Reduced support tickets about "how to show ticket"
- Event staff report smooth check-in process
- Professional appearance compared to competitors

---

## Risks & Mitigation

| Risk | Impact | Probability | Mitigation Strategy |
|------|--------|-------------|---------------------|
| PDF generation performance degradation | High | Medium | Implement caching, async generation, optimize images |
| QR codes not scannable when printed | High | Low | Test with multiple printers, use high DPI and error correction |
| Mobile layout breaks on edge-case devices | Medium | Medium | Comprehensive device testing, progressive enhancement |
| ReportLab library learning curve slows development | Medium | Medium | Allocate buffer time, use examples and documentation |
| PDF file sizes exceed limit | Low | Medium | Compress images, optimize PDF structure, test file sizes |
| Missing QR codes for old tickets | Low | Low | Regenerate QR codes during migration, handle gracefully |

---

## Open Questions

1. **Branding:** What specific logo file and brand colors should be used in PDF header?
2. **Terms:** Should PDF include terms & conditions or liability disclaimer text?
3. **Internationalization:** English only or support multiple languages?
4. **Customer Info:** Should customer name and email appear on ticket?
5. **Barcode:** Include 1D barcode as alternative to QR code?
6. **Ticket Invalidation:** How to visually mark used/cancelled tickets in PDF?

---

## Glossary

- **QR Code:** Quick Response code, 2D barcode containing ticket verification token
- **ReportLab:** Python library for programmatic PDF generation
- **Responsive Design:** Web design approach for optimal viewing across devices
- **DPI:** Dots Per Inch, measure of print resolution
- **Verification Token:** Unique UUID or signed JWT identifying a specific ticket
- **EventSeat:** Phase 1 booking model (event-level seats)
- **SessionSeat:** Phase 2 booking model (session-specific seats)

---

## References

### Existing Code
- Ticket services: `bookings/ticket_services.py`
- Current serializer: `bookings/serializers.py` (CustomerTicketSerializer)
- QR generation: `generate_ticket_qr()` function
- Basic PDF: `_simple_pdf()` and `build_ticket_download()` functions

### External Documentation
- ReportLab User Guide: https://www.reportlab.com/docs/reportlab-userguide.pdf
- QR Code Specification: ISO/IEC 18004
- WCAG 2.1 Guidelines: https://www.w3.org/WAI/WCAG21/quickref/

---

## Approval

| Role | Name | Date | Signature |
|------|------|------|-----------|
| Product Owner | | | |
| Tech Lead | | | |
| UX Designer | | | |

---

**Document Status:** Draft  
**Last Updated:** 2024-12-04  
**Version:** 1.0
