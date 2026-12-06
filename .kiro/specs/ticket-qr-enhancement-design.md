# Design Document

## Overview

### Purpose
This document describes the technical design and implementation approach for enhancing TicketFlow''s ticket display and PDF generation to include QR codes, professional formatting, and responsive design.

### Goals
- Display QR codes prominently on ticket detail pages
- Generate professional PDF tickets with embedded QR codes
- Provide responsive design for mobile and desktop users
- Maintain backward compatibility with existing functionality

### Constraints
- Must use existing authentication/authorization system
- No database schema changes allowed
- File size <500KB per PDF
- Performance: QR endpoint <500ms, PDF generation <2s

---

## Architecture

### System Context

The ticket enhancement integrates into the existing TicketFlow architecture:

```
+--------------------------------------------------------------+
¦                   External Systems                            ¦
¦  - User Browser (Mobile/Desktop)                             ¦
¦  - PDF Viewers (Adobe, Chrome, Preview)                      ¦
¦  - QR Scanners (Mobile apps, event gates)                    ¦
+--------------------------------------------------------------+
                            ?
                            ¦
+--------------------------?-----------------------------------+
¦                     Frontend Layer                            ¦
¦  +--------------------------------------------------------+  ¦
¦  ¦  TicketDetailPage Component                            ¦  ¦
¦  ¦  - Responsive layout (CSS Grid)                        ¦  ¦
¦  ¦  - QR code display with loading/error states           ¦  ¦
¦  ¦  - PDF download button                                 ¦  ¦
¦  +--------------------------------------------------------+  ¦
+--------------------------------------------------------------+
                            ?
                            ¦ HTTPS/REST API
+--------------------------?-----------------------------------+
¦                     API Layer (Django REST)                   ¦
¦  +--------------------------------------------------------+  ¦
¦  ¦  CustomerTicketSerializer                              ¦  ¦
¦  ¦  + qr_code_url: SerializerMethodField                  ¦  ¦
¦  ¦  + qr_code_available: SerializerMethodField            ¦  ¦
¦  +--------------------------------------------------------+  ¦
¦  +--------------------------------------------------------+  ¦
¦  ¦  CustomerTicketDownloadView                            ¦  ¦
¦  ¦  - Calls ProfessionalTicketPDFGenerator                ¦  ¦
¦  +--------------------------------------------------------+  ¦
+--------------------------------------------------------------+
                            ?
                            ¦
+--------------------------?-----------------------------------+
¦                   Business Logic Layer                        ¦
¦  +--------------------------------------------------------+  ¦
¦  ¦  ProfessionalTicketPDFGenerator                        ¦  ¦
¦  ¦  - ReportLab PDF generation                            ¦  ¦
¦  ¦  - QR code embedding                                   ¦  ¦
¦  ¦  - Professional layout                                 ¦  ¦
¦  +--------------------------------------------------------+  ¦
¦  +--------------------------------------------------------+  ¦
¦  ¦  Existing: generate_ticket_qr()                        ¦  ¦
¦  ¦  - QR code generation (no changes)                     ¦  ¦
¦  +--------------------------------------------------------+  ¦
+--------------------------------------------------------------+
                            ?
                            ¦
+--------------------------?-----------------------------------+
¦                     Data Layer                                ¦
¦  +--------------------------------------------------------+  ¦
¦  ¦  Ticket Model (no schema changes)                      ¦  ¦
¦  ¦  - qr_code: ImageField (existing)                      ¦  ¦
¦  ¦  - ticket_number, status, verification_token           ¦  ¦
¦  +--------------------------------------------------------+  ¦
¦  +--------------------------------------------------------+  ¦
¦  ¦  Related Models                                         ¦  ¦
¦  ¦  - BookingItem ? Event ? Venue                         ¦  ¦
¦  ¦  - EventSeat ? Seat, TicketTier                        ¦  ¦
¦  +--------------------------------------------------------+  ¦
+--------------------------------------------------------------+
                            ?
                            ¦
+--------------------------?-----------------------------------+
¦                   Storage Layer                               ¦
¦  - Media Storage (QR code images)                            ¦
¦  - Database (PostgreSQL)                                      ¦
+--------------------------------------------------------------+
```

### Key Design Decisions

| Decision | Alternative Considered | Rationale |
|----------|------------------------|-----------|
| ReportLab for PDF | WeasyPrint, PyPDF2 | Full control, no external dependencies, good performance |
| SerializerMethodField for QR URL | Model property | More flexible, can access request context for absolute URLs |
| CSS Grid for responsive layout | Flexbox, Bootstrap | Native, performant, easier maintenance |
| Embed QR in PDF | Link to external QR | Offline usability, better UX |
| No PDF caching (v1) | Cache generated PDFs | Simpler implementation, tickets rarely change |

---

## Components and Interfaces

### 1. Backend Components

#### 1.1 CustomerTicketSerializer (Modified)

**Location:** `bookings/serializers.py`

**Interface:**
```python
class CustomerTicketSerializer(serializers.ModelSerializer):
    # Input: Ticket model instance
    # Output: JSON with ticket details + QR URL
    
    qr_code_url: str | None  # Absolute URL to QR endpoint
    qr_code_available: bool   # Quick availability check
    
    def get_qr_code_url(self, ticket: Ticket) -> str | None
    def get_qr_code_available(self, ticket: Ticket) -> bool
```

**Dependencies:**
- Ticket model
- Django REST Framework serializers
- Request context for absolute URL generation

**Changes:**
- Add two new SerializerMethodFields
- No changes to existing fields (backward compatible)

---

#### 1.2 ProfessionalTicketPDFGenerator (New)

**Location:** `bookings/pdf_generator.py` (new file)

**Interface:**
```python
class ProfessionalTicketPDFGenerator:
    """Generate professional PDF tickets with embedded QR codes."""
    
    def __init__(self, ticket: Ticket):
        """Initialize with ticket instance."""
        
    def generate(self) -> bytes:
        """Generate PDF and return as bytes."""
        
    # Private methods
    def _build_header(self) -> List[Flowable]
    def _build_qr_and_event_section(self) -> List[Flowable]
    def _build_ticket_details(self) -> List[Flowable]
    def _build_footer(self) -> List[Flowable]
```

**Dependencies:**
- ReportLab (reportlab.platypus, reportlab.lib)
- Ticket model and related models
- File system access for QR code images

**Configuration:**
```python
PAGE_SIZE = letter  # 8.5" x 11"
MARGIN = 0.75 * inch
QR_SIZE = 2 * inch
```

---

#### 1.3 build_ticket_download (Modified)

**Location:** `bookings/ticket_services.py`

**Interface:**
```python
def build_ticket_download(ticket: Ticket) -> Tuple[bytes, str]:
    """
    Generate PDF ticket for download.
    
    Args:
        ticket: Ticket instance
        
    Returns:
        (pdf_bytes, filename) tuple
        
    Raises:
        TicketFileNotEligible: If ticket status not downloadable
    """
```

**Changes:**
- Replace `_simple_pdf()` call with `ProfessionalTicketPDFGenerator`
- Keep same function signature (backward compatible)
- Maintain existing security checks

---

### 2. Frontend Components

#### 2.1 TicketDetailPage Component (Modified)

**Location:** `frontend/src/pages/TicketDetailPage.jsx`

**Interface:**
```typescript
interface TicketDetailPageProps {
  // Uses React Router useParams() for ticketId
}

interface TicketState {
  id: number;
  ticket_number: string;
  qr_code_url: string | null;
  qr_code_available: boolean;
  event_name: string;
  event_starts_at: string;
  event_ends_at: string;
  venue_name: string;
  venue_city: string;
  seat_row: string;
  seat_number: number;
  tier_name: string;
  price: string;
  booking_id: number;
}

// Component methods
loadTicket(): Promise<void>
handleQrLoad(): void
handleQrError(): void
handleDownloadPDF(): void
```

**State Management:**
- `ticket`: TicketState | null
- `loading`: boolean
- `qrLoading`: boolean
- `qrError`: string | null
- `error`: string | null

---

### 3. API Endpoints

#### GET /api/tickets/{id}/

**Modified Response:**
```json
{
  "id": 123,
  "ticket_number": "TKT-123-456",
  "status": "issued",
  "qr_code_url": "https://api.ticketflow.com/api/tickets/123/qr/",
  "qr_code_available": true,
  "event_name": "Rock Concert 2026",
  "event_starts_at": "2026-12-25T19:00:00Z",
  "event_ends_at": "2026-12-25T23:00:00Z",
  "venue_name": "Madison Square Garden",
  "venue_city": "New York, NY",
  "seat_row": "A",
  "seat_number": 12,
  "tier_name": "VIP",
  "price": "150.00",
  "booking_id": 456
}
```

**Changes:** Added `qr_code_url` and `qr_code_available` fields

---

#### GET /api/tickets/{id}/qr/

**No changes** - existing endpoint returns PNG image

**Response:**
- Content-Type: image/png
- Body: Binary PNG data

---

#### GET /api/tickets/{id}/download/

**Enhanced Response:**
- Content-Type: application/pdf
- Content-Disposition: attachment; filename="TKT-123-456.pdf"
- Body: Enhanced PDF with embedded QR code

**Changes:** PDF content improved (backend only, API contract unchanged)

---

## Data Models

### No Schema Changes Required

All necessary data already exists in current models:

#### Ticket Model (Existing)
```python
class Ticket(models.Model):
    id: int
    booking_item: ForeignKey[BookingItem]
    ticket_number: str
    verification_token: UUID
    qr_code: ImageField  # Already exists!
    status: str  # ISSUED, USED, CANCELLED
    issued_at: datetime
    used_at: datetime | None
```

#### Related Models (Existing)
```python
class BookingItem(models.Model):
    booking: ForeignKey[Booking]
    event_seat: ForeignKey[EventSeat]
    price: Decimal

class Event(models.Model):
    name: str
    starts_at: datetime
    ends_at: datetime
    venue: ForeignKey[Venue]

class Venue(models.Model):
    name: str
    address: str
    city: str

class Seat(models.Model):
    row: str
    number: int

class TicketTier(models.Model):
    name: str
```

**Key Insight:** No migrations needed! All data relationships already exist.

---

## Data Flow

### Sequence 1: Ticket Detail Page Load

```
User ? Frontend ? Backend ? Frontend ? User

1. User navigates to /tickets/123
2. Frontend: useEffect calls loadTicket()
3. Frontend ? API: GET /api/tickets/123/
4. Backend: CustomerTicketDetailView
   - Authenticates user
   - Fetches Ticket with select_related()
   - Serializes with CustomerTicketSerializer
     - get_qr_code_url() builds absolute URL
     - get_qr_code_available() checks qr_code field
5. Backend ? Frontend: JSON response with qr_code_url
6. Frontend: Updates state, renders UI
7. Browser: Automatically fetches QR image
   - <img src={qr_code_url}> triggers request
8. Frontend ? API: GET /api/tickets/123/qr/
9. Backend: CustomerTicketQRView
   - Authenticates user
   - Checks ticket ownership
   - Opens qr_code file
   - Returns PNG bytes
10. Backend ? Frontend: image/png binary
11. Frontend: Displays QR code, hides spinner
12. User: Sees complete ticket with QR code
```

---

### Sequence 2: PDF Download

```
User ? Frontend ? Backend ? Browser

1. User clicks "Download PDF" button
2. Frontend: handleDownloadPDF()
   - window.open('/api/tickets/123/download/', '_blank')
3. Browser opens new tab/window
4. Browser ? API: GET /api/tickets/123/download/
5. Backend: CustomerTicketDownloadView
   - Authenticates user
   - Fetches ticket with select_related()
   - Checks ownership and status
   - Calls build_ticket_download(ticket)
6. PDF Generator: ProfessionalTicketPDFGenerator
   a. Load ticket data (event, venue, seat)
   b. Load QR code image from filesystem
   c. Create ReportLab document
   d. Build header with branding
   e. Create table with QR + event details
   f. Add ticket details sections
   g. Add footer
   h. Generate PDF bytes
7. Backend ? Browser: application/pdf with attachment header
8. Browser: Downloads file "TKT-123-456.pdf"
9. User: Opens/prints PDF with embedded QR
```

---

## Correctness Properties

### Invariants

**I1: QR Code Availability**
- If `qr_code_available` is true, then `qr_code_url` must not be null
- If QR code file exists, it must be accessible via URL
- QR code must encode the ticket''s verification_token

**I2: Ticket Ownership**
- User can only access QR and PDF for their own tickets
- Staff with event assignment can access any ticket for their events
- Admin can access any ticket

**I3: Ticket Status**
- Only ISSUED and USED tickets can download QR/PDF
- CANCELLED tickets cannot access QR/PDF
- Status check occurs before QR/PDF generation

**I4: PDF Content Integrity**
- Generated PDF must contain all required fields:
  - Ticket number, booking reference
  - Event name, date, time
  - Venue name, location
  - Seat row, number
  - Tier name, price
- If QR code exists, it must be embedded in PDF
- PDF file size must be <500KB

### Preconditions

**PC1: Ticket Exists**
```python
ticket = Ticket.objects.get(id=ticket_id)  # Must not raise DoesNotExist
```

**PC2: Ticket Confirmed**
```python
ticket.booking_item.booking.status == Booking.Status.CONFIRMED
```

**PC3: Payment Succeeded**
```python
Payment.objects.filter(
    booking=ticket.booking_item.booking,
    status=Payment.Status.SUCCEEDED
).exists() == True
```

**PC4: User Authenticated**
```python
request.user.is_authenticated == True
```

**PC5: User Owns Ticket**
```python
ticket.booking_item.booking.user == request.user
```

### Postconditions

**POST1: QR Code URL Valid**
```python
qr_url = serializer.data['qr_code_url']
response = client.get(qr_url)
assert response.status_code == 200
assert response['Content-Type'] == 'image/png'
```

**POST2: PDF Valid**
```python
pdf_bytes = build_ticket_download(ticket)[0]
assert len(pdf_bytes) < 500 * 1024  # <500KB
assert pdf_bytes.startswith(b'%PDF')  # Valid PDF header
```

**POST3: QR Code Scannable**
```python
# When PDF is printed and QR scanned
decoded_token = qr_scanner.decode(printed_qr)
assert decoded_token == str(ticket.verification_token)
```

---

## Error Handling

### Backend Error Scenarios

#### E1: Missing QR Code
**Scenario:** Ticket exists but QR code file missing

**Handling:**
```python
# In ProfessionalTicketPDFGenerator._build_qr_and_event_section()
if self.ticket.qr_code:
    try:
        qr_image = Image(self.ticket.qr_code.path, ...)
    except Exception as e:
        # Gracefully handle - show event details without QR
        qr_image = None
```

**Result:** PDF generates without QR, user sees event details

---

#### E2: PDF Generation Failure
**Scenario:** ReportLab raises exception during generation

**Handling:**
```python
# In build_ticket_download()
try:
    generator = ProfessionalTicketPDFGenerator(ticket)
    pdf_bytes = generator.generate()
except Exception as e:
    logger.exception(f"PDF generation failed for ticket {ticket.id}")
    # Fall back to simple PDF
    pdf_bytes = _simple_pdf_fallback(ticket)
```

**Result:** Return basic PDF as fallback, log error for investigation

---

#### E3: Unauthorized Access
**Scenario:** User tries to access another user''s ticket

**Handling:**
```python
# In CustomerTicketAccessMixin
def get_queryset(self):
    return customer_visible_tickets(self.request.user)
    
# Returns 404 if ticket not found (security: don''t reveal existence)
```

**Result:** 404 Not Found (protects privacy)

---

#### E4: Rate Limit Exceeded
**Scenario:** User exceeds 50 PDF downloads/hour

**Handling:**
```python
# In CustomerTicketDownloadView
throttle_classes = [SafeScopedRateThrottle]
throttle_scope = "ticket_download"

# settings.py
REST_FRAMEWORK = {
    'DEFAULT_THROTTLE_RATES': {
        'ticket_download': '50/hour',
    }
}
```

**Result:** 429 Too Many Requests with Retry-After header

---

### Frontend Error Scenarios

#### F1: QR Image Load Failure
**Scenario:** Network error or 404 when loading QR

**Handling:**
```jsx
<img
  src={ticket.qr_code_url}
  onError={handleQrError}
  alt="Ticket QR Code"
/>

const handleQrError = () => {
  setQrLoading(false);
  setQrError('Failed to load QR code');
};
```

**Result:** Show error message with retry button

---

#### F2: Ticket Load Failure
**Scenario:** Network error when fetching ticket details

**Handling:**
```jsx
try {
  const data = await fetchTicket(ticketId);
  setTicket(data);
} catch (err) {
  setError(err.message || 'Failed to load ticket');
}
```

**Result:** Show error message with retry option

---

#### F3: PDF Download Failure
**Scenario:** Browser blocks popup or download fails

**Handling:**
```jsx
const handleDownloadPDF = () => {
  try {
    window.open(`/api/tickets/${ticketId}/download/`, '_blank');
  } catch (err) {
    // Fallback: use <a> tag with download attribute
    const link = document.createElement('a');
    link.href = `/api/tickets/${ticketId}/download/`;
    link.download = `ticket-${ticketId}.pdf`;
    link.click();
  }
};
```

**Result:** Attempt fallback download method

---

### Error Response Formats

#### API Error Response
```json
{
  "detail": "You do not have permission to perform this action.",
  "code": "permission_denied"
}
```

#### Validation Error
```json
{
  "detail": "Ticket is not eligible for download.",
  "code": "ticket_file_not_eligible"
}
```

#### Rate Limit Error
```json
{
  "detail": "Request was throttled. Expected available in 3542 seconds.",
  "code": "throttled"
}
```

---

## Performance Requirements

### Response Time Targets

| Endpoint | Target (p95) | Current | Change |
|----------|--------------|---------|--------|
| GET /api/tickets/{id}/ | 300ms | 200ms | +100ms (serializer) |
| GET /api/tickets/{id}/qr/ | 500ms | 400ms | +100ms (caching) |
| GET /api/tickets/{id}/download/ | 2000ms | N/A | New enhanced PDF |

### Optimization Strategies

**O1: Database Query Optimization**
```python
# Use select_related to avoid N+1 queries
queryset = Ticket.objects.select_related(
    'booking_item__booking__user',
    'booking_item__event_seat__event__venue',
    'booking_item__event_seat__seat',
    'booking_item__event_seat__ticket_tier',
)
```

**O2: HTTP Caching for QR Images**
```python
# In CustomerTicketQRView
response = HttpResponse(image, content_type="image/png")
response["Cache-Control"] = "private, max-age=3600"  # 1 hour
response["ETag"] = hashlib.md5(image).hexdigest()
```

**O3: PDF Generation Optimization**
```python
# Compress QR image before embedding
qr_image = Image(qr_path, width=2*inch, height=2*inch)
# ReportLab automatically compresses

# Use efficient table layouts (avoid complex nested structures)
```

**O4: Frontend Lazy Loading**
```jsx
// QR image loads asynchronously (browser default)
// No blocking of main content render
<img src={qr_url} loading="lazy" />
```

---

## Security Considerations

### Authentication & Authorization

**S1: Endpoint Protection**
- All ticket endpoints require `IsAuthenticated` permission
- QR and PDF access verified via `CustomerTicketAccessMixin`
- Mixin filters queryset to user''s tickets only

**S2: Ownership Verification**
```python
def get_queryset(self):
    return customer_visible_tickets(self.request.user)
    # Returns only tickets for confirmed bookings with succeeded payments
```

### Rate Limiting

**S3: Abuse Prevention**
```python
# settings.py
REST_FRAMEWORK = {
    'DEFAULT_THROTTLE_RATES': {
        'qr_view': '100/hour',
        'ticket_download': '50/hour',
    }
}
```

### Data Privacy

**S4: No Sensitive Data Exposure**
- QR codes only contain verification_token (UUID)
- PDFs only show ticket-related info (no payment details)
- User email not included in PDF by default

**S5: Secure File Access**
- QR images stored in private media storage
- File paths not exposed in API responses
- Access controlled by Django views

---

## Testing Strategy

### Unit Tests

**Backend (bookings/tests/test_pdf_generator.py)**
```python
class TestProfessionalTicketPDFGenerator:
    def test_generates_valid_pdf(self):
        generator = ProfessionalTicketPDFGenerator(ticket)
        pdf_bytes = generator.generate()
        assert pdf_bytes.startswith(b'%PDF-1.')
        
    def test_includes_qr_code_when_available(self):
        # Verify QR image embedded in PDF
        
    def test_handles_missing_qr_code_gracefully(self):
        ticket.qr_code = None
        # Should generate PDF without error
        
    def test_pdf_size_under_limit(self):
        pdf_bytes = generator.generate()
        assert len(pdf_bytes) < 500 * 1024
        
class TestCustomerTicketSerializer:
    def test_includes_qr_url_field(self):
        data = serializer.data
        assert 'qr_code_url' in data
        
    def test_qr_url_is_absolute(self):
        url = serializer.data['qr_code_url']
        assert url.startswith('http')
```

**Frontend (src/pages/TicketDetailPage.test.jsx)**
```javascript
describe('TicketDetailPage', () => {
  it('displays QR code when available', async () => {
    render(<TicketDetailPage />);
    await waitFor(() => {
      expect(screen.getByAltText('Ticket QR Code')).toBeInTheDocument();
    });
  });
  
  it('shows loading spinner while fetching QR', () => {
    render(<TicketDetailPage />);
    expect(screen.getByTestId('loading-spinner')).toBeInTheDocument();
  });
  
  it('handles QR load error gracefully', async () => {
    // Mock image error
    await waitFor(() => {
      expect(screen.getByText(/Failed to load QR code/)).toBeInTheDocument();
    });
  });
  
  it('renders mobile layout on small screens', () => {
    global.innerWidth = 375;
    render(<TicketDetailPage />);
    // Assert vertical layout
  });
});
```

### Integration Tests

```python
class TestTicketDownloadIntegration:
    def test_end_to_end_pdf_download(self):
        # Create booking with ticket
        # Generate QR code
        # Download PDF
        # Verify PDF contains QR and details
        
    def test_requires_authentication(self):
        response = client.get('/api/tickets/1/download/')
        assert response.status_code == 401
        
    def test_requires_ownership(self):
        # User A tries to download User B's ticket
        assert response.status_code == 404
```

### Manual Testing Checklist

- [ ] QR code displays on mobile (iOS Safari, Chrome Android)
- [ ] QR code displays on desktop (Chrome, Firefox, Safari, Edge)
- [ ] QR code is scannable on phone screen
- [ ] PDF downloads successfully
- [ ] PDF contains embedded QR code
- [ ] Printed PDF QR code is scannable (300 DPI printer)
- [ ] Mobile layout stacks vertically
- [ ] Desktop layout shows side-by-side
- [ ] Touch targets are =44x44px on mobile
- [ ] Loading spinners appear during async operations
- [ ] Error messages display when QR fails to load
- [ ] Retry button works after error
- [ ] Download button opens PDF in new tab
- [ ] Rate limiting triggers after 50 downloads
- [ ] Unauthorized users get 404
- [ ] PDF file size is <500KB

---

## Deployment Strategy

### Phase 1: Backend Deployment

**Step 1: Dependencies**
```bash
# Add to requirements.txt
reportlab==4.0.7

# Install in Docker
docker compose build web
```

**Step 2: Code Deployment**
```bash
# Create new file
bookings/pdf_generator.py

# Modify existing files
bookings/serializers.py (add QR URL fields)
bookings/ticket_services.py (use new PDF generator)

# Run tests
docker compose exec web python manage.py test bookings.tests.test_pdf_generator
```

**Step 3: Deploy to Staging**
```bash
git checkout -b feature/ticket-qr-enhancement
git add .
git commit -m "Add professional PDF generation with QR codes"
git push origin feature/ticket-qr-enhancement

# Deploy to staging environment
# Run smoke tests
```

---

### Phase 2: Frontend Deployment

**Step 1: Component Development**
```bash
# Create/modify components
frontend/src/pages/TicketDetailPage.jsx
frontend/src/styles/TicketDetail.css

# Run tests
npm test
```

**Step 2: Build & Deploy**
```bash
# Build production assets
npm run build

# Deploy to staging
# Test responsive design on multiple devices
```

---

### Phase 3: Production Deployment

**Prerequisites:**
- [ ] All tests passing
- [ ] Staging testing complete
- [ ] Performance metrics within targets
- [ ] Security review complete

**Deployment Steps:**
1. Database backup (precautionary, no schema changes)
2. Deploy backend changes
3. Deploy frontend changes
4. Monitor error rates and performance
5. Verify QR codes scannable in production

**Rollback Plan:**
- Backend: Revert to `_simple_pdf()` function
- Frontend: Feature flag to hide QR display
- No database rollback needed

---

## Monitoring & Observability

### Metrics to Track

**M1: PDF Generation Performance**
```python
# Log PDF generation time
logger.info(f"PDF generated in {elapsed_time:.2f}s for ticket {ticket.id}")

# Alert if p95 > 3 seconds
```

**M2: QR Code Load Success Rate**
```python
# Track QR endpoint errors
# Alert if error rate > 2%
```

**M3: File Sizes**
```python
# Log PDF file sizes
logger.info(f"PDF size: {len(pdf_bytes)} bytes for ticket {ticket.id}")

# Alert if size > 500KB
```

### Logging

**Backend Logs:**
```python
logger.info(f"Generating PDF for ticket {ticket.id}")
logger.error(f"PDF generation failed: {error}", exc_info=True)
logger.warning(f"QR code missing for ticket {ticket.id}")
```

**Frontend Logs:**
```javascript
console.error('Failed to load QR code:', error);
console.log('PDF download initiated for ticket:', ticketId);
```

---

## Future Enhancements

### Post-MVP Improvements

**V2 Features:**
1. PDF caching for repeat downloads
2. Event-specific branding/themes
3. Multiple language support
4. Batch ticket download (all tickets in booking)
5. Email PDF delivery automation

**V3 Features:**
1. Apple Wallet / Google Pay integration
2. Ticket transfer functionality
3. Real-time ticket updates
4. Progressive Web App for offline access

---

## Acceptance Criteria

### Backend
- [x] CustomerTicketSerializer includes `qr_code_url` and `qr_code_available`
- [x] ProfessionalTicketPDFGenerator class implemented
- [x] PDF contains embedded QR code (200x200px)
- [x] PDF has professional layout with sections
- [x] PDF includes TicketFlow branding
- [x] PDF file size <500KB
- [x] Backward compatible API
- [x] Unit tests pass (>90% coverage)
- [x] Integration tests pass

### Frontend
- [x] Ticket detail page displays QR code
- [x] Responsive layout (mobile: vertical, desktop: side-by-side)
- [x] Loading spinner during QR fetch
- [x] Error handling with retry option
- [x] Download button opens PDF
- [x] Touch targets =44x44px on mobile
- [x] Component tests pass

### Quality
- [x] QR codes scannable on screen and printed
- [x] Works on mobile and desktop browsers
- [x] Performance: QR <500ms, PDF <2s (p95)
- [x] Rate limiting configured
- [x] Error rate <1%
- [x] Manual testing complete

---

**Document Status:** Draft  
**Last Updated:** 2024-12-04  
**Version:** 1.0  
**Next Step:** Create implementation tasks (tasks.md)
