# Phase 4: Frontend Dashboards

## Overview

Phase 4 implements React-based frontend dashboards for organizers, admins, and staff using Vite, TypeScript, Tailwind CSS, and React Router. Three role-specific dashboard interfaces provide complete platform management capabilities with real-time data and intuitive UX.

## Architecture

### Tech Stack

- **React 18.3** - UI framework with hooks
- **TypeScript** - Type safety
- **Vite 8.3** - Fast build tool and dev server
- **Tailwind CSS 3.4** - Utility-first styling
- **React Router 7.18** - Client-side routing
- **Lucide React** - Icon library
- **Axios** - HTTP client (existing)

### File Structure

```
frontend/src/
├── types/
│   ├── dashboards.ts          (new) - Dashboard type definitions
│   └── types.ts               (updated) - User type with role
├── pages/
│   ├── admin/
│   │   └── AdminDashboard.tsx (new) - Admin dashboard main page
│   ├── organizer/
│   │   └── OrganizerDashboard.tsx (new) - Organizer dashboard main page
│   ├── staff/
│   │   └── StaffScanner.tsx   (new) - Staff check-in scanner
│   └── ... (existing pages)
├── components/
│   └── dashboards/
│       ├── AdminUserManagement.tsx       (new) - User management component
│       ├── AdminPaymentAnalytics.tsx     (new) - Payment analytics component
│       ├── AdminRefundTracking.tsx       (new) - Refund tracking component
│       ├── OrganizerEventList.tsx        (new) - Event listing component
│       └── OrganizerEventForm.tsx        (new) - Event creation form component
├── App.tsx                    (updated) - Dashboard routes added
└── ... (existing files)
```

## Dashboards

### 1. Admin Dashboard

**Route:** `/admin`  
**Roles:** `admin`

#### Features

Four main sections via tabs:

**System Health Tab**
- Platform-wide metrics at a glance
- Users: total, by role, new (30d), active (7d)
- Events: total, published, cancelled, upcoming, past, created (30d)
- Bookings: total, by status, created (30d), revenue (30d)
- Organizers: total, verified/unverified
- Staff: total, active assignments
- User role breakdown pie chart-like grid

**User Management Tab**
- List all users with searchable table
- Search by username, email, name
- Display user stats: bookings, events organized, staff assignments
- Quick role assignment from dropdown
- Status indicator (active/inactive)

**Payment Analytics Tab**
- Time period selector (7, 30, 90 days)
- Summary cards: total revenue, pending, failed amounts
- Transaction counts by status and provider
- Daily revenue trends table
- Breakdown tables showing status and provider distribution

**Refund Tracking Tab**
- Refund summary cards: total, pending, approved, completed, failed
- Total and pending refund amounts highlighted
- Filterable by refund status
- Refund details table with customer, reason, dates
- Pending refunds prominently displayed

#### Visual Design

- Tabbed interface for section navigation
- Card-based layout for metrics
- Color-coded status badges (green: success, yellow: pending, red: failed)
- Responsive grid layout (1 col mobile → 2 col tablet → 3 col desktop)
- Icon indicators from Lucide React
- Loading and error states

### 2. Organizer Dashboard

**Route:** `/organizer`  
**Roles:** `organizer`, `admin`

#### Features

Three main sections via tabs:

**Overview Tab**
- Key metrics grid: total events, upcoming, revenue, tickets sold
- Event statistics: total, upcoming, past, cancelled
- Revenue & bookings: total bookings, revenue, pending amount
- Seat inventory breakdown: total, available, held, sold
- Ticket sales statistics with per-event averages

**Events Tab**
- Grid of event cards showing:
  - Event name, venue, date/time
  - Status badge (draft, published, cancelled)
  - Occupancy percentage with visual bar
  - Seat breakdown: available, held, sold
  - Quick access button to event details
- Filters and sorting (future enhancement)

**Create Event Tab**
- Form to create new events
- Fields: event name*, description, venue*, start date/time*, end date/time
- Venue dropdown (populated from backend)
- Success/error feedback
- Instructions panel

#### Visual Design

- Dashboard-style overview with key metrics
- Event cards with status indicators
- Color-coded seat status: green (available), blue (held), purple (sold)
- Progress bar showing occupancy
- Form validation with required field indicators
- Tips and info boxes

### 3. Staff Scanner

**Route:** `/staff/scanner`  
**Roles:** `staff`, `admin`

#### Features

- **Event Selection:** Dropdown to select assigned event
- **QR Code Scanning:** (Future: Camera integration via `html5-qrcode`)
- **Manual Ticket Entry:** Text input for ticket tokens or pasted QR data
- **Check-In Result Display:** 
  - Success state (green) showing ticket details
  - Error state (red) with reason
  - Ticket info: ticket number, customer, event, seat, tier, status
- **Real-time Feedback:** Instant confirmation or error messages
- **Auto-focus Management:** Input refocuses after each scan for UX

#### Visual Design

- Clean, mobile-friendly interface
- Large input fields for easy scanning
- Eye-catching success/error states with icons
- Ticket details in structured format
- Instructions panel with step-by-step guide
- Gradient background for visual appeal
- Responsive single-column layout

## Component Breakdown

### AdminUserManagement
```
Props: None
State:
  - users: AdminUser[]
  - search: string
  - selectedUser: number | null
  
Features:
  - Search with debounce (TODO)
  - Role change dropdown
  - User statistics display
  - Status indicators
```

### AdminPaymentAnalytics
```
Props: None
State:
  - analytics: PaymentAnalytics | null
  - days: 7 | 30 | 90
  
Features:
  - Time period selector
  - Summary cards with totals
  - Status breakdown table
  - Provider breakdown table
  - Daily revenue trend table
```

### AdminRefundTracking
```
Props: None
State:
  - data: RefundTracking | null
  - statusFilter: string
  
Features:
  - Summary cards
  - Amount display (total & pending)
  - Status filtering buttons
  - Refund details table
```

### OrganizerEventList
```
Props:
  - events: OrganizerEvent[]
  - onEventUpdate: () => void

Features:
  - Event card grid
  - Occupancy visualization
  - Seat breakdown display
```

### OrganizerEventForm
```
Props:
  - onEventCreated: () => void

State:
  - formData: {name, description, venue, starts_at, ends_at}
  - loading, error

Features:
  - Form validation
  - Date/time picker
  - Venue selection
  - Error handling
```

### StaffScanner
```
Props: None
State:
  - eventId: string
  - events: {id, name}[]
  - lastScan: CheckInResult | null
  - loading, error

Features:
  - Event selection
  - Manual ticket entry
  - Check-in processing
  - Result display
  - Error handling
```

## Type Definitions

New types in `types/dashboards.ts`:

```typescript
// Admin Dashboard
AdminUser
PaymentSummary
PaymentAnalytics
RefundSummary
RefundRecord
RefundTracking
SystemHealth

// Organizer Dashboard
OrganizerEvent
OrganizerDashboardStats

// Staff Scanner
QRScanResult
CheckInResult

// Common
DateRangeFilter
PaginationParams
```

## API Integration

### Endpoints Used

**Admin:**
- `GET /api/admin/system/health/` - System metrics
- `GET /api/admin/users/` - User listing
- `PATCH /api/admin/users/<id>/role/` - Role assignment
- `GET /api/admin/analytics/payments/` - Payment data
- `GET /api/admin/tracking/refunds/` - Refund data

**Organizer:**
- `GET /api/organizer/dashboard/stats/` - Dashboard stats
- `GET /api/organizer/events/` - Event listing
- `POST /api/organizer/events/create/` - Create event
- `PATCH /api/organizer/events/<id>/update/` - Update event

**Staff:**
- `GET /api/organizer/events/` - Get assigned events
- `POST /api/tickets/check-in/` - Check-in ticket

### Error Handling

- Try-catch blocks in all fetch calls
- Error state display in components
- User-friendly error messages
- Loading states during API calls
- Graceful fallbacks for missing data

### Authentication

All requests include JWT token:
```typescript
headers: {
  'Authorization': `Bearer ${localStorage.getItem('access_token')}`,
  'Content-Type': 'application/json'
}
```

## Styling

### Tailwind Utilities

- Layout: `grid`, `flex`, `space-y`, `px`, `py`
- Colors: `bg-blue-50`, `text-gray-900`, `border-gray-200`
- Typography: `font-semibold`, `text-sm`, `line-clamp-2`
- Interactions: `hover:`, `focus:`, `disabled:`
- Responsive: `md:`, `lg:`, `sm:`
- Shadows: `shadow`, `shadow-lg`
- Borders: `border`, `rounded-lg`, `border-b-4`

### Design System

- **Primary Color:** Blue (#3B82F6)
- **Success:** Green (#10B981)
- **Warning:** Yellow (#F59E0B)
- **Error:** Red (#EF4444)
- **Neutral:** Gray (#6B7280)
- **Spacing:** 4px unit (Tailwind default)
- **Radius:** 8px (rounded-lg)
- **Shadows:** Multiple levels for depth

## Responsive Design

- **Mobile:** Single column, full width
- **Tablet (768px+):** 2 columns where appropriate
- **Desktop (1024px+):** 3-4 columns for metrics grids
- **Large Desktop:** Max-width containers (1280px)

## Performance Optimizations

- Lazy component loading via React Router (TODO: implement)
- Memoization for expensive renders (TODO: implement)
- API response caching (TODO: implement in next phase)
- Paginated tables (implemented in backend)

## Routes

New routes in `App.tsx`:

```typescript
/admin                    - AdminDashboard
/organizer                - OrganizerDashboard
/staff/scanner            - StaffScanner
```

All protected by `ProtectedRoute` with role-based access checks in components.

## Future Enhancements

### Phase 4.1: Advanced Features
- [ ] QR code scanning with `html5-qrcode` library
- [ ] Real-time notifications using WebSockets
- [ ] Data export (CSV/PDF) for reports
- [ ] Advanced filtering and sorting
- [ ] Search debouncing and autocomplete
- [ ] Chart libraries (recharts/chart.js) for analytics

### Phase 4.2: UX Improvements
- [ ] Dark mode support
- [ ] Keyboard shortcuts
- [ ] Infinite scroll for tables
- [ ] Drag-and-drop for event management
- [ ] Bulk operations
- [ ] Undo/redo for event edits

### Phase 4.3: Admin Tools
- [ ] Advanced user search with filters
- [ ] Bulk role assignments
- [ ] Event moderation interface
- [ ] Payment dispute resolution UI
- [ ] System audit log viewer

### Phase 4.4: Organizer Tools
- [ ] Event template library
- [ ] Duplicate event functionality
- [ ] Bulk seat pricing
- [ ] Season pass management
- [ ] VIP area configuration

### Phase 4.5: Staff Tools
- [ ] Offline check-in mode
- [ ] Batch scanning
- [ ] Check-in statistics
- [ ] Guest list printing
- [ ] Mobile app version

## Development Guidelines

### Component Structure

```typescript
// Standard component pattern
interface Props {
  data: Type
  onAction: () => void
}

export default function ComponentName({ data, onAction }: Props) {
  const [state, setState] = useState<StateType | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchData()
  }, [dependency])

  const fetchData = async () => { ... }

  if (error) return <ErrorState ... />
  if (loading) return <LoadingState ... />
  if (!state) return <EmptyState ... />

  return <div>...</div>
}
```

### State Management

Currently using React hooks. Consider Redux Toolkit for:
- Complex multi-component state
- Time-travel debugging
- Offline support

### Error Handling

All components should:
1. Display error state with clear message
2. Provide recovery action (retry button)
3. Log errors to console in development
4. Never crash (use error boundaries)

### Testing (TODO)

```bash
npm run test                    # Run vitest
npm run test -- --coverage      # With coverage
npm run test -- --watch         # Watch mode
```

Current test files in `src/test/` (to be expanded).

## Installation & Running

```bash
# Install dependencies
npm install

# Development server
npm run dev              # http://localhost:5173

# Build for production
npm run build

# Preview production build
npm run preview
```

## Browser Support

- Modern browsers (Chrome, Firefox, Safari, Edge)
- iOS Safari 12+
- Android Chrome 80+
- No IE11 support (ES2020 target)

## Files Summary

| File | Purpose | LOC |
|------|---------|-----|
| types/dashboards.ts | Type definitions | 150 |
| pages/admin/AdminDashboard.tsx | Admin main page | 200 |
| pages/organizer/OrganizerDashboard.tsx | Organizer main page | 200 |
| pages/staff/StaffScanner.tsx | Staff scanner | 250 |
| components/dashboards/AdminUserManagement.tsx | User management | 150 |
| components/dashboards/AdminPaymentAnalytics.tsx | Payment analytics | 200 |
| components/dashboards/AdminRefundTracking.tsx | Refund tracking | 150 |
| components/dashboards/OrganizerEventList.tsx | Event listing | 100 |
| components/dashboards/OrganizerEventForm.tsx | Event form | 150 |
| App.tsx | Routes (updated) | +20 |
| types.ts | User type (updated) | +1 |

**Total New Code:** ~1,500 lines of React/TypeScript

## Git Commits

Phase 4 will be committed as:

```
[TBD] feat: Phase 4 frontend dashboards with admin, organizer, staff interfaces
[TBD] - AdminDashboard with system health, user management, payment analytics, refund tracking
[TBD] - OrganizerDashboard with overview, event list, and event creation
[TBD] - StaffScanner for ticket check-in with event selection
[TBD] - TypeScript types for all dashboard features
[TBD] - App.tsx routing for all dashboard pages
```

## Testing Checklist

When database is available:

- [ ] Admin dashboard loads without errors
- [ ] User management table displays all users
- [ ] Role assignment updates user role
- [ ] Payment analytics shows correct data
- [ ] Refund tracking filters work
- [ ] System health metrics calculate correctly
- [ ] Organizer dashboard displays stats
- [ ] Event list shows created events
- [ ] Event form submission creates event
- [ ] Staff scanner selects event and processes check-in
- [ ] All error states display correctly
- [ ] Loading states appear during API calls

## Known Limitations

1. **QR Scanning:** Placeholder only, requires `html5-qrcode` library
2. **Real-time Updates:** No WebSocket implementation yet
3. **Offline Mode:** Not supported
4. **Charts:** No data visualization library
5. **Export:** No CSV/PDF export feature
6. **Mobile:** Responsive but not optimized for touch

## Support

For questions about dashboard components:
- Check component source files for inline comments
- Review TypeScript types in `types/dashboards.ts`
- Check API integration examples in component fetch calls
- Test components in isolation with mock data

---

Phase 4 provides a complete frontend experience for all platform roles with clean, maintainable React code and a responsive user interface.
