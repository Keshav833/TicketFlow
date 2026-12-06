# Tasks

## Task 1: Add QR Code URL to Ticket Serializer
**Depends on:** None  
**Blocks:** Task 4 (Frontend implementation needs API changes)

### Description
Enhance the `CustomerTicketSerializer` to include QR code URL and availability fields in the API response.

### Implementation Details
1. Open `bookings/serializers.py`
2. Locate `CustomerTicketSerializer` class
3. Add two new fields:
   - `qr_code_url`: SerializerMethodField returning absolute URL
   - `qr_code_available`: SerializerMethodField returning boolean
4. Implement `get_qr_code_url(self, ticket)` method
   - Check if `ticket.qr_code` exists
   - Use `self.context.get(''request'')` to build absolute URL
   - Return URL to QR endpoint: `/api/tickets/{id}/qr/`
5. Implement `get_qr_code_available(self, ticket)` method
   - Return `bool(ticket.qr_code)`
6. Add new fields to `Meta.fields` list

### Code Example
```python
class CustomerTicketSerializer(serializers.ModelSerializer):
    # ... existing fields ...
    qr_code_url = serializers.SerializerMethodField()
    qr_code_available = serializers.SerializerMethodField()
    
    class Meta:
        model = Ticket
        fields = [
            # ... existing fields ...
            "qr_code_url",
            "qr_code_available",
        ]
    
    def get_qr_code_url(self, ticket) -> str | None:
        if not ticket.qr_code:
            return None
        request = self.context.get(''request'')
        if request:
            from django.urls import reverse
            return request.build_absolute_uri(
                reverse(''customer-ticket-qr'', kwargs={''pk'': ticket.pk})
            )
        return None
    
    def get_qr_code_available(self, ticket) -> bool:
        return bool(ticket.qr_code)
```

### Testing
- [ ] Add unit test: `test_serializer_includes_qr_url_field`
- [ ] Add unit test: `test_qr_url_is_absolute_when_request_in_context`
- [ ] Add unit test: `test_qr_url_is_none_when_no_qr_code`
- [ ] Add unit test: `test_qr_code_available_returns_boolean`
- [ ] Manual test: GET /api/tickets/{id}/ and verify new fields in response

### Acceptance Criteria
- [x] `qr_code_url` field present in API response
- [x] URL is absolute (includes domain)
- [x] URL is null when QR code doesn''t exist
- [x] `qr_code_available` boolean field present
- [x] Backward compatible (existing fields unchanged)
- [x] All tests pass

---

## Task 2: Create Professional PDF Generator Class
**Depends on:** None  
**Blocks:** Task 3 (PDF service needs generator)

### Description
Create a new `ProfessionalTicketPDFGenerator` class using ReportLab to generate well-formatted PDF tickets with embedded QR codes.

### Implementation Details
1. Create new file: `bookings/pdf_generator.py`
2. Add ReportLab imports
3. Create `ProfessionalTicketPDFGenerator` class
4. Implement `__init__(self, ticket)` to store ticket and related data
5. Implement `generate(self) -> bytes` main method
6. Implement private helper methods:
   - `_build_header()`: TicketFlow branding
   - `_build_qr_and_event_section()`: QR + event details side-by-side
   - `_build_ticket_details()`: Seat, booking, customer info
   - `_build_footer()`: Support contact info
7. Add error handling for missing QR codes
8. Configure constants (PAGE_SIZE, MARGIN, QR_SIZE)

### Code Structure
```python
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from io import BytesIO

class ProfessionalTicketPDFGenerator:
    PAGE_SIZE = letter
    MARGIN = 0.75 * inch
    QR_SIZE = 2 * inch
    
    def __init__(self, ticket):
        self.ticket = ticket
        self.booking_item = ticket.booking_item
        self.booking = self.booking_item.booking
        self.event = self.booking_item.event_seat.event
        self.venue = self.event.venue
        self.seat = self.booking_item.event_seat.seat
        self.tier = self.booking_item.event_seat.ticket_tier
        
    def generate(self) -> bytes:
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=self.PAGE_SIZE, ...)
        elements = []
        elements.extend(self._build_header())
        elements.append(Spacer(1, 0.3 * inch))
        elements.extend(self._build_qr_and_event_section())
        # ... more sections
        doc.build(elements)
        return buffer.getvalue()
```

### Testing
- [ ] Add unit test: `test_generates_valid_pdf`
- [ ] Add unit test: `test_pdf_starts_with_pdf_header`
- [ ] Add unit test: `test_includes_qr_code_when_available`
- [ ] Add unit test: `test_handles_missing_qr_code_gracefully`
- [ ] Add unit test: `test_pdf_size_under_500kb`
- [ ] Add unit test: `test_includes_all_required_fields`
- [ ] Manual test: Generate PDF, open in viewer, verify layout
- [ ] Manual test: Print PDF, scan QR code with phone

### Acceptance Criteria
- [x] Class generates valid PDF bytes
- [x] PDF includes embedded QR code (200x200px)
- [x] PDF has header with TicketFlow branding
- [x] PDF has structured sections (event, venue, seat, booking)
- [x] PDF has footer with support contact
- [x] File size <500KB
- [x] Handles missing QR codes gracefully
- [x] All tests pass

---

## Task 3: Update PDF Download Service
**Depends on:** Task 2 (needs PDF generator)  
**Blocks:** None

### Description
Update the `build_ticket_download` function to use the new `ProfessionalTicketPDFGenerator` instead of the basic `_simple_pdf` function.

### Implementation Details
1. Open `bookings/ticket_services.py`
2. Locate `build_ticket_download(ticket)` function
3. Import `ProfessionalTicketPDFGenerator`
4. Replace `_simple_pdf()` call with generator
5. Keep existing security checks (`ensure_customer_file_access`)
6. Keep same return signature: `(pdf_bytes, filename)`
7. Add error handling with fallback to `_simple_pdf` if needed
8. Keep `_simple_pdf()` function for fallback (don''t delete)

### Code Changes
```python
def build_ticket_download(ticket):
    """Build a downloadable ticket document from stored ticket data."""
    ensure_customer_file_access(ticket)
    
    try:
        # Use new professional PDF generator
        from bookings.pdf_generator import ProfessionalTicketPDFGenerator
        generator = ProfessionalTicketPDFGenerator(ticket)
        pdf_bytes = generator.generate()
    except Exception as e:
        # Fallback to simple PDF if generation fails
        logger.exception(f"Professional PDF generation failed for ticket {ticket.id}")
        pdf_bytes = _simple_pdf([
            "TicketFlow Ticket",
            f"Ticket: {ticket.ticket_number}",
            # ... basic info ...
        ])
    
    filename = ticket_download_filename(ticket.ticket_number)
    return pdf_bytes, filename
```

### Testing
- [ ] Add integration test: `test_pdf_download_uses_professional_generator`
- [ ] Add integration test: `test_fallback_to_simple_pdf_on_error`
- [ ] Add integration test: `test_pdf_download_requires_authentication`
- [ ] Add integration test: `test_pdf_download_requires_ownership`
- [ ] Manual test: Download PDF via API, verify enhanced format

### Acceptance Criteria
- [x] `build_ticket_download` uses new generator
- [x] Existing security checks remain
- [x] Function signature unchanged (backward compatible)
- [x] Fallback mechanism works
- [x] Error logging implemented
- [x] All tests pass

---

## Task 4: Create Responsive Ticket Detail Page (Frontend)
**Depends on:** Task 1 (needs API changes)  
**Blocks:** None

### Description
Create or update the ticket detail page component to display QR codes and ticket information with responsive design for mobile and desktop.

### Implementation Details
1. Create/update `frontend/src/pages/TicketDetailPage.jsx`
2. Set up state management:
   - `ticket`, `loading`, `qrLoading`, `qrError`, `error`
3. Implement `useEffect` to fetch ticket on mount
4. Implement `loadTicket()` function to call API
5. Implement QR image handlers:
   - `handleQrLoad()`: Hide loading spinner
   - `handleQrError()`: Show error message
6. Implement `handleDownloadPDF()`: Open PDF in new tab
7. Create JSX structure:
   - Header with title and download button
   - QR section with image and loading/error states
   - Details section with event, venue, seat, booking info
8. Apply responsive layout classes

### Component Structure
```jsx
const TicketDetailPage = () => {
  const { ticketId } = useParams();
  const [ticket, setTicket] = useState(null);
  const [loading, setLoading] = useState(true);
  const [qrLoading, setQrLoading] = useState(true);
  const [qrError, setQrError] = useState(null);

  useEffect(() => {
    loadTicket();
  }, [ticketId]);

  const loadTicket = async () => {
    try {
      const data = await fetchTicket(ticketId);
      setTicket(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="ticket-detail-page">
      {/* Header, QR section, Details section */}
    </div>
  );
};
```

### Testing
- [ ] Add component test: `test_displays_qr_code_when_available`
- [ ] Add component test: `test_shows_loading_spinner_while_fetching`
- [ ] Add component test: `test_handles_qr_load_error_gracefully`
- [ ] Add component test: `test_download_button_opens_pdf`
- [ ] Add component test: `test_mobile_layout_stacks_vertically`
- [ ] Add component test: `test_desktop_layout_side_by_side`
- [ ] Manual test: View on mobile device (iOS, Android)
- [ ] Manual test: View on desktop browsers (Chrome, Firefox, Safari, Edge)

### Acceptance Criteria
- [x] QR code displays prominently
- [x] QR code has loading state
- [x] QR code has error state with retry
- [x] Download button opens PDF in new tab
- [x] Mobile layout is vertical
- [x] Desktop layout is side-by-side
- [x] Touch targets =44x44px on mobile
- [x] All tests pass

---

## Task 5: Add Responsive CSS Styles
**Depends on:** Task 4 (component structure needed)  
**Blocks:** None

### Description
Create CSS styles for the ticket detail page with responsive design, mobile-first approach, and accessibility considerations.

### Implementation Details
1. Create `frontend/src/styles/TicketDetail.css`
2. Define base styles for ticket container
3. Create header styles (title, download button)
4. Create QR section styles (container, image, loading, error)
5. Create details section styles (groups, headings, text)
6. Add media query for desktop (=768px):
   - Two-column grid layout
   - Side-by-side QR and details
7. Add mobile optimizations (<768px):
   - Vertical stack
   - Full-width buttons
   - Larger touch targets
8. Add loading spinner animation
9. Add accessibility enhancements:
   - Reduced motion support
   - High contrast mode support
10. Import CSS in component

### CSS Structure
```css
.ticket-detail-page {
  padding: 1rem;
  max-width: 1200px;
  margin: 0 auto;
}

.ticket-content {
  display: grid;
  grid-template-columns: 1fr;
  gap: 2rem;
}

@media (min-width: 768px) {
  .ticket-content {
    grid-template-columns: 300px 1fr;
  }
}

.qr-section {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.download-button {
  min-width: 44px;
  min-height: 44px;
  /* ... more styles ... */
}
```

### Testing
- [ ] Manual test: Verify mobile layout on phone (portrait/landscape)
- [ ] Manual test: Verify desktop layout on large screen
- [ ] Manual test: Verify tablet layout (iPad, etc.)
- [ ] Manual test: Touch targets are easy to tap on mobile
- [ ] Manual test: Text is readable without zooming
- [ ] Accessibility test: Check with screen reader
- [ ] Accessibility test: Keyboard navigation works
- [ ] Accessibility test: Color contrast meets WCAG AA

### Acceptance Criteria
- [x] Mobile layout stacks vertically
- [x] Desktop layout shows side-by-side
- [x] Breakpoint at 768px works correctly
- [x] Touch targets =44x44px on mobile
- [x] Loading spinner animates smoothly
- [x] Error states are visible
- [x] Reduced motion support added
- [x] High contrast mode support added
- [x] All accessibility checks pass

---

## Task 6: Add ReportLab Dependency
**Depends on:** None  
**Blocks:** Task 2 (PDF generator needs ReportLab)

### Description
Add ReportLab to project dependencies and update Docker configuration to install it.

### Implementation Details
1. Add to `requirements.txt`:
   ```
   reportlab==4.0.7
   ```
2. Rebuild Docker image:
   ```bash
   docker compose build web
   ```
3. Verify installation:
   ```bash
   docker compose exec web python -c "import reportlab; print(reportlab.Version)"
   ```
4. Update documentation if needed

### Testing
- [ ] Verify Docker build succeeds
- [ ] Verify ReportLab imports work
- [ ] Verify no conflicts with existing dependencies

### Acceptance Criteria
- [x] ReportLab added to requirements.txt
- [x] Docker image builds successfully
- [x] Import works in Python container
- [x] No dependency conflicts

---

## Task 7: Write Backend Unit Tests
**Depends on:** Task 1, Task 2, Task 3  
**Blocks:** None

### Description
Create comprehensive unit tests for the new backend functionality (serializer, PDF generator, service).

### Implementation Details
1. Create `bookings/tests/test_pdf_generator.py`
2. Create `bookings/tests/test_ticket_serializer_qr.py`
3. Write tests for `ProfessionalTicketPDFGenerator`:
   - Valid PDF generation
   - QR code embedding
   - Missing QR code handling
   - File size validation
   - Content validation
4. Write tests for `CustomerTicketSerializer`:
   - QR URL field present
   - QR URL is absolute
   - QR URL is null when no QR
   - QR available boolean
5. Write tests for `build_ticket_download`:
   - Uses professional generator
   - Fallback mechanism
   - Error handling
6. Run tests: `docker compose exec web python manage.py test bookings.tests.test_pdf_generator bookings.tests.test_ticket_serializer_qr`

### Test Examples
```python
# test_pdf_generator.py
def test_generates_valid_pdf(self):
    generator = ProfessionalTicketPDFGenerator(self.ticket)
    pdf_bytes = generator.generate()
    self.assertTrue(pdf_bytes.startswith(b''%PDF''))
    self.assertLess(len(pdf_bytes), 500 * 1024)

# test_ticket_serializer_qr.py
def test_includes_qr_url_field(self):
    serializer = CustomerTicketSerializer(self.ticket, context={''request'': self.request})
    self.assertIn(''qr_code_url'', serializer.data)
    self.assertTrue(serializer.data[''qr_code_url''].startswith(''http''))
```

### Acceptance Criteria
- [x] All serializer tests pass
- [x] All PDF generator tests pass
- [x] All service tests pass
- [x] Code coverage >90% for new code
- [x] Tests run in CI/CD pipeline

---

## Task 8: Write Frontend Component Tests
**Depends on:** Task 4, Task 5  
**Blocks:** None

### Description
Create component tests for the ticket detail page using React Testing Library.

### Implementation Details
1. Create `frontend/src/pages/TicketDetailPage.test.jsx`
2. Set up test utilities and mocks
3. Write tests:
   - QR code display
   - Loading states
   - Error handling
   - Download button
   - Responsive layout
4. Mock API calls using MSW or similar
5. Run tests: `npm test`

### Test Examples
```javascript
describe(''TicketDetailPage'', () => {
  it(''displays QR code when available'', async () => {
    render(<TicketDetailPage />);
    await waitFor(() => {
      expect(screen.getByAltText(''Ticket QR Code'')).toBeInTheDocument();
    });
  });

  it(''shows loading spinner while fetching'', () => {
    render(<TicketDetailPage />);
    expect(screen.getByTestId(''loading-spinner'')).toBeInTheDocument();
  });

  it(''handles QR error gracefully'', async () => {
    // Mock image error
    await waitFor(() => {
      expect(screen.getByText(/Failed to load QR code/)).toBeInTheDocument();
      expect(screen.getByText(/Retry/)).toBeInTheDocument();
    });
  });
});
```

### Acceptance Criteria
- [x] All component tests pass
- [x] Loading states tested
- [x] Error states tested
- [x] User interactions tested
- [x] Responsive behavior tested
- [x] Tests run in CI/CD pipeline

---

## Task 9: Integration Testing
**Depends on:** Task 1, Task 2, Task 3, Task 4, Task 5  
**Blocks:** None

### Description
Perform end-to-end integration testing of the complete ticket display and PDF download flow.

### Implementation Details
1. Set up test environment (staging or local Docker)
2. Create test booking with ticket and QR code
3. Test scenarios:
   - View ticket detail page
   - Load QR code successfully
   - Download PDF successfully
   - Print PDF and scan QR
   - Test on mobile device
   - Test on desktop browser
   - Test error scenarios
4. Document any issues found
5. Verify performance metrics

### Test Cases
- [ ] User can view ticket with QR code
- [ ] QR code is scannable on phone screen
- [ ] PDF downloads with embedded QR
- [ ] Printed PDF QR code is scannable
- [ ] Mobile layout works (iPhone, Android)
- [ ] Desktop layout works (Chrome, Firefox, Safari, Edge)
- [ ] Rate limiting works (50 PDFs/hour)
- [ ] Unauthorized access returns 404
- [ ] Missing QR handled gracefully
- [ ] Performance: QR <500ms, PDF <2s

### Acceptance Criteria
- [x] All integration test scenarios pass
- [x] QR codes scannable on screen and printed
- [x] Mobile and desktop layouts work
- [x] Performance targets met
- [x] Security requirements met
- [x] No critical bugs found

---

## Task 10: Documentation and Deployment
**Depends on:** All previous tasks  
**Blocks:** None

### Description
Update documentation and deploy the feature to production.

### Implementation Details
1. Update API documentation (OpenAPI/Swagger):
   - Document new serializer fields
   - Update endpoint descriptions
2. Update user documentation:
   - How to view tickets
   - How to download PDFs
   - How to use QR codes at events
3. Create deployment checklist
4. Deploy to staging:
   ```bash
   git checkout -b feature/ticket-qr-enhancement
   git push origin feature/ticket-qr-enhancement
   # Create PR, review, merge
   ```
5. Deploy to production:
   - Backend deployment
   - Frontend deployment
   - Monitor for errors
6. Verify in production:
   - Create test booking
   - View ticket page
   - Download PDF
   - Scan QR code

### Deployment Checklist
- [ ] All tests passing
- [ ] Code review complete
- [ ] API documentation updated
- [ ] User documentation updated
- [ ] Staging testing complete
- [ ] Performance monitoring set up
- [ ] Error monitoring configured
- [ ] Rollback plan documented
- [ ] Deploy backend
- [ ] Deploy frontend
- [ ] Verify production functionality
- [ ] Monitor error rates and performance
- [ ] Collect user feedback

### Acceptance Criteria
- [x] Documentation updated
- [x] Feature deployed to production
- [x] Production verification complete
- [x] No critical issues in production
- [x] Error rate <1%
- [x] Performance targets met in production
- [x] User feedback collected

---

## Summary

**Total Tasks:** 10  
**Estimated Effort:** 5-7 days

**Task Dependencies:**
```
Task 1 (Serializer) ----------------+
                                     ?
Task 2 (PDF Generator) ------? Task 4 (Frontend)
         ¦                            ¦
         ?                            ?
Task 3 (Service) --------------? Task 5 (CSS)
         ¦                            ¦
         +----------------------------¦
         ?                            ?
Task 6 (Dependency) --? Task 7 (Backend Tests)
                                     ¦
                                     ?
                        Task 8 (Frontend Tests)
                                     ¦
                                     ?
                        Task 9 (Integration)
                                     ¦
                                     ?
                        Task 10 (Deployment)
```

**Suggested Order:**
1. Task 6 (Dependency) - Quick, unblocks Task 2
2. Task 1 (Serializer) - Quick, unblocks Task 4
3. Task 2 (PDF Generator) - Core backend work
4. Task 3 (Service) - Connect generator to API
5. Task 7 (Backend Tests) - Verify backend complete
6. Task 4 (Frontend) - Core frontend work
7. Task 5 (CSS) - Polish frontend
8. Task 8 (Frontend Tests) - Verify frontend complete
9. Task 9 (Integration) - End-to-end verification
10. Task 10 (Deployment) - Ship it!

**Risk Mitigation:**
- Backend and frontend can be developed in parallel after Task 1
- Fallback mechanism ensures production stability
- Comprehensive testing before deployment
- Monitoring and rollback plan in place
