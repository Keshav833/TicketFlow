#!/bin/bash
# Phase 1 Verification Script
# Run this after database is available to verify all Phase 1 implementations

echo "=========================================="
echo "TicketFlow Phase 1 Verification"
echo "=========================================="
echo ""

# Check Python
echo "✓ Python version:"
python --version
echo ""

# Apply migrations
echo "✓ Applying migrations..."
python manage.py migrate --no-input
if [ $? -ne 0 ]; then
    echo "❌ Migration failed"
    exit 1
fi
echo "✓ Migrations applied successfully"
echo ""

# Run Phase 1 tests
echo "✓ Running Phase 1 tests..."
pytest core/tests.py -v --tb=short
if [ $? -ne 0 ]; then
    echo "❌ Some tests failed"
    exit 1
fi
echo ""

# Run specific test classes
echo "✓ Test class breakdown:"
echo ""

echo "  1. Role Fields Tests:"
pytest core/tests.py::TestRoleFields -v

echo ""
echo "  2. EventStaff Assignment Tests:"
pytest core/tests.py::TestEventStaffAssignment -v

echo ""
echo "  3. Organizer Access Control Tests:"
pytest core/tests.py::TestOrganizerCanAccessOwnEvent -v

echo ""
echo "  4. Staff Access Control Tests:"
pytest core/tests.py::TestStaffAccessControl -v

echo ""
echo "  5. Audit Logging Tests:"
pytest core/tests.py::TestAuditLogging -v

echo ""
echo "  6. Permission Classes Tests:"
pytest core/tests.py::TestPermissionClasses -v

echo ""
echo "=========================================="
echo "✅ Phase 1 Verification Complete"
echo "=========================================="
echo ""
echo "Summary:"
echo "  ✓ User role field working"
echo "  ✓ Organizer & EventStaff models created"
echo "  ✓ AuditLog model working"
echo "  ✓ Permission classes functioning"
echo "  ✓ Check-in validation enforcing staff assignment"
echo ""
echo "Ready for Phase 2 implementation"
