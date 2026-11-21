@echo off
REM Phase 1 Verification Script for Windows
REM Run this after database is available to verify all Phase 1 implementations

setlocal enabledelayedexpansion

echo ==========================================
echo TicketFlow Phase 1 Verification
echo ==========================================
echo.

REM Check Python
echo [*] Python version:
python --version
echo.

REM Activate virtual environment (adjust path if needed)
call .\venv\Scripts\activate.bat

REM Apply migrations
echo [*] Applying migrations...
python manage.py migrate --no-input
if errorlevel 1 (
    echo [X] Migration failed
    exit /b 1
)
echo [OK] Migrations applied successfully
echo.

REM Run Phase 1 tests
echo [*] Running Phase 1 tests...
python -m pytest core\tests.py -v --tb=short
if errorlevel 1 (
    echo [X] Some tests failed
    exit /b 1
)
echo.

echo [*] Test class breakdown:
echo.

echo   1. Role Fields Tests:
python -m pytest core\tests.py::TestRoleFields -v
echo.

echo   2. EventStaff Assignment Tests:
python -m pytest core\tests.py::TestEventStaffAssignment -v
echo.

echo   3. Organizer Access Control Tests:
python -m pytest core\tests.py::TestOrganizerCanAccessOwnEvent -v
echo.

echo   4. Staff Access Control Tests:
python -m pytest core\tests.py::TestStaffAccessControl -v
echo.

echo   5. Audit Logging Tests:
python -m pytest core\tests.py::TestAuditLogging -v
echo.

echo   6. Permission Classes Tests:
python -m pytest core\tests.py::TestPermissionClasses -v

echo.
echo ==========================================
echo [OK] Phase 1 Verification Complete
echo ==========================================
echo.
echo Summary:
echo   [OK] User role field working
echo   [OK] Organizer and EventStaff models created
echo   [OK] AuditLog model working
echo   [OK] Permission classes functioning
echo   [OK] Check-in validation enforcing staff assignment
echo.
echo Ready for Phase 2 implementation
echo.

endlocal
