#!/bin/bash

# cURL Examples for QR Code API Testing
# 
# These examples show how to test the customer ticket endpoint
# and verify that QR code fields are present and correctly formatted.

# ============================================================
# Configuration
# ============================================================

# Set these variables based on your setup:
API_BASE_URL="http://localhost:8000/api"
API_TOKEN="your_token_here"  # Set from: docker-compose exec web python manage.py shell
TICKET_ID=1  # Set to your actual ticket ID

# Or set them from environment:
# export API_TOKEN="your_token_here"
# export API_BASE_URL="http://localhost:8000/api"
# TICKET_ID=1

echo "API_BASE_URL: $API_BASE_URL"
echo "API_TOKEN: ${API_TOKEN:0:10}... (truncated)"
echo "TICKET_ID: $TICKET_ID"
echo ""

# ============================================================
# Test 1: List all customer tickets
# ============================================================
echo "============================================================"
echo "TEST 1: List all customer tickets"
echo "============================================================"
echo ""
echo "Command:"
echo "curl -X GET \"$API_BASE_URL/customer/tickets/\" \\"
echo "  -H 'Authorization: Token $API_TOKEN' \\"
echo "  -H 'Content-Type: application/json'"
echo ""
echo "Response:"
echo ""

curl -X GET "$API_BASE_URL/customer/tickets/" \
  -H "Authorization: Token $API_TOKEN" \
  -H "Content-Type: application/json" \
  -s | jq '.' 2>/dev/null || \
curl -X GET "$API_BASE_URL/customer/tickets/" \
  -H "Authorization: Token $API_TOKEN" \
  -H "Content-Type: application/json"

echo ""
echo ""

# ============================================================
# Test 2: Get specific ticket details (PRIMARY TEST)
# ============================================================
echo "============================================================"
echo "TEST 2: Get specific ticket details - QR fields check"
echo "============================================================"
echo ""
echo "Command:"
echo "curl -X GET \"$API_BASE_URL/customer/tickets/$TICKET_ID/\" \\"
echo "  -H 'Authorization: Token $API_TOKEN' \\"
echo "  -H 'Content-Type: application/json'"
echo ""
echo "Response:"
echo ""

RESPONSE=$(curl -X GET "$API_BASE_URL/customer/tickets/$TICKET_ID/" \
  -H "Authorization: Token $API_TOKEN" \
  -H "Content-Type: application/json" \
  -s)

# Try to pretty-print if jq is available
if command -v jq &> /dev/null; then
    echo "$RESPONSE" | jq '.'
else
    echo "$RESPONSE"
fi

echo ""
echo "Parsing response for QR fields..."
echo ""

# Extract and verify QR fields
if command -v jq &> /dev/null; then
    QR_AVAILABLE=$(echo "$RESPONSE" | jq '.qr_available' 2>/dev/null)
    QR_CODE_URL=$(echo "$RESPONSE" | jq '.qr_code_url' 2>/dev/null)
    QR_CODE_AVAILABLE=$(echo "$RESPONSE" | jq '.qr_code_available' 2>/dev/null)
    
    echo "✓ qr_available: $QR_AVAILABLE"
    echo "✓ qr_code_url: $QR_CODE_URL"
    echo "✓ qr_code_available: $QR_CODE_AVAILABLE"
    echo ""
    
    # Verify field types
    if [ "$QR_AVAILABLE" = "true" ] || [ "$QR_AVAILABLE" = "false" ]; then
        echo "✓ qr_available is boolean"
    else
        echo "✗ qr_available is not boolean: $QR_AVAILABLE"
    fi
    
    if [ "$QR_CODE_URL" = "null" ] || [[ "$QR_CODE_URL" == "\"http"* ]]; then
        echo "✓ qr_code_url is null or starts with http"
    else
        echo "✗ qr_code_url is invalid: $QR_CODE_URL"
    fi
    
    if [ "$QR_CODE_AVAILABLE" = "true" ] || [ "$QR_CODE_AVAILABLE" = "false" ]; then
        echo "✓ qr_code_available is boolean"
    else
        echo "✗ qr_code_available is not boolean: $QR_CODE_AVAILABLE"
    fi
else
    echo "Install jq for automatic field verification:"
    echo "  Linux: sudo apt-get install jq"
    echo "  macOS: brew install jq"
    echo "  Or manually check the JSON response above"
fi

echo ""
echo ""

# ============================================================
# Test 3: Get QR code image
# ============================================================
echo "============================================================"
echo "TEST 3: Get QR code image endpoint"
echo "============================================================"
echo ""
echo "Command:"
echo "curl -X GET \"$API_BASE_URL/customer/tickets/$TICKET_ID/qr/\" \\"
echo "  -H 'Authorization: Token $API_TOKEN' \\"
echo "  -o ticket_qr.png"
echo ""
echo "Response:"
echo ""

curl -i -X GET "$API_BASE_URL/customer/tickets/$TICKET_ID/qr/" \
  -H "Authorization: Token $API_TOKEN" \
  -o /tmp/ticket_qr_$TICKET_ID.png 2>&1 | head -20

echo ""
echo "QR code saved to: /tmp/ticket_qr_$TICKET_ID.png"
echo ""
echo ""

# ============================================================
# Test 4: Verify authentication required
# ============================================================
echo "============================================================"
echo "TEST 4: Verify authentication is required (should fail)"
echo "============================================================"
echo ""
echo "Command (without token):"
echo "curl -X GET \"$API_BASE_URL/customer/tickets/$TICKET_ID/\" \\"
echo "  -H 'Content-Type: application/json'"
echo ""
echo "Response (expect 401 Unauthorized):"
echo ""

curl -i -X GET "$API_BASE_URL/customer/tickets/$TICKET_ID/" \
  -H "Content-Type: application/json" 2>&1 | head -20

echo ""
echo ""

# ============================================================
# Test 5: Expected response format
# ============================================================
echo "============================================================"
echo "TEST 5: Expected response format (without QR code)"
echo "============================================================"
echo ""
echo "If no QR code has been generated, expect:"
echo ""
cat << 'EOF'
{
  "id": 1,
  "ticket_number": "TKT-1-1",
  "status": "issued",
  "issued_at": "2024-01-15T10:30:00Z",
  "used_at": null,
  "booking_id": 1,
  "booking_status": "confirmed",
  "price": "750.00",
  "event_id": 1,
  "event_name": "Test Event",
  "event_starts_at": "2024-01-20T10:00:00Z",
  "event_ends_at": "2024-01-20T12:00:00Z",
  "venue_name": "Test Venue",
  "venue_city": "Mumbai",
  "seat_row": "A",
  "seat_number": 1,
  "tier_name": "Standard",
  "qr_available": false,
  "qr_code_url": null,
  "qr_code_available": false
}
EOF

echo ""
echo ""

echo "============================================================"
echo "TEST 6: Expected response format (with QR code)"
echo "============================================================"
echo ""
echo "If QR code has been generated, expect:"
echo ""
cat << 'EOF'
{
  "id": 1,
  "ticket_number": "TKT-1-1",
  "status": "issued",
  "issued_at": "2024-01-15T10:30:00Z",
  "used_at": null,
  "booking_id": 1,
  "booking_status": "confirmed",
  "price": "750.00",
  "event_id": 1,
  "event_name": "Test Event",
  "event_starts_at": "2024-01-20T10:00:00Z",
  "event_ends_at": "2024-01-20T12:00:00Z",
  "venue_name": "Test Venue",
  "venue_city": "Mumbai",
  "seat_row": "A",
  "seat_number": 1,
  "tier_name": "Standard",
  "qr_available": true,
  "qr_code_url": "http://localhost:8000/api/customer/tickets/1/qr/",
  "qr_code_available": true
}
EOF

echo ""
echo ""

# ============================================================
# Common cURL options explained
# ============================================================
echo "============================================================"
echo "Common cURL options"
echo "============================================================"
echo ""
echo "  -X GET              HTTP method (GET, POST, etc.)"
echo "  -H 'Header: value'  Add HTTP header"
echo "  -d '{...}'          Send JSON body"
echo "  -s                  Silent mode (no progress)"
echo "  -i                  Include response headers"
echo "  -o file             Save response to file"
echo "  -u user:pass        Basic authentication"
echo ""

echo "For pretty-printing JSON, install jq:"
echo "  brew install jq            (macOS)"
echo "  sudo apt install jq        (Ubuntu/Debian)"
echo "  choco install jq           (Windows with Chocolatey)"
echo ""
echo "Then pipe curl output:"
echo "  curl ... | jq '.'"
echo ""
