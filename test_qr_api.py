#!/usr/bin/env python3
"""
Manual API test for customer ticket QR code fields

Usage:
    export API_TOKEN='your_token_here'
    python test_qr_api.py <ticket_id>

Example:
    python test_qr_api.py 1
"""
import os
import sys
import json
import requests
from typing import Optional, Dict, Any

# Configuration
BASE_URL = os.getenv('API_BASE_URL', 'http://localhost:8000/api')
API_TOKEN = os.getenv('API_TOKEN', '')

class TicketAPITester:
    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip('/')
        self.token = token
        self.session = requests.Session()
        if token:
            self.session.headers.update({'Authorization': f'Token {token}'})
        self.session.headers.update({'Content-Type': 'application/json'})

    def test_list_tickets(self) -> bool:
        """Test GET /api/customer/tickets/"""
        print("\n" + "="*70)
        print("TEST 1: List Customer Tickets")
        print("="*70)
        
        try:
            url = f"{self.base_url}/customer/tickets/"
            response = self.session.get(url)
            
            print(f"Request: GET {url}")
            print(f"Status Code: {response.status_code}")
            
            if response.status_code == 401:
                print("❌ FAILED: Unauthorized (401)")
                print("   Please provide valid API_TOKEN")
                return False
            
            if response.status_code != 200:
                print(f"❌ FAILED: Expected 200, got {response.status_code}")
                print(f"   Response: {response.text}")
                return False
            
            data = response.json()
            print(f"✓ Response Status: {response.status_code}")
            print(f"✓ Total Tickets: {data.get('count', 0)}")
            
            if data.get('results'):
                print(f"✓ First ticket in list:")
                print(json.dumps(data['results'][0], indent=2))
                return True
            else:
                print("⚠ No tickets found in list")
                return True
                
        except Exception as e:
            print(f"❌ ERROR: {e}")
            return False

    def test_ticket_detail(self, ticket_id: int) -> bool:
        """Test GET /api/customer/tickets/{ticket_id}/"""
        print("\n" + "="*70)
        print(f"TEST 2: Get Ticket Detail (ID: {ticket_id})")
        print("="*70)
        
        try:
            url = f"{self.base_url}/customer/tickets/{ticket_id}/"
            response = self.session.get(url)
            
            print(f"Request: GET {url}")
            print(f"Status Code: {response.status_code}")
            
            if response.status_code == 404:
                print("❌ FAILED: Ticket not found (404)")
                return False
            
            if response.status_code != 200:
                print(f"❌ FAILED: Expected 200, got {response.status_code}")
                print(f"   Response: {response.text}")
                return False
            
            data = response.json()
            print(f"✓ Response Status: {response.status_code}")
            print("\nFull Response:")
            print(json.dumps(data, indent=2))
            
            # Verify required QR fields
            print("\n" + "-"*70)
            print("QR FIELD VERIFICATION")
            print("-"*70)
            
            verification_results = self._verify_qr_fields(data)
            return all(verification_results.values())
            
        except Exception as e:
            print(f"❌ ERROR: {e}")
            return False

    def _verify_qr_fields(self, ticket_data: Dict[str, Any]) -> Dict[str, bool]:
        """Verify QR code fields are present and correctly formatted"""
        results = {}
        
        # Check qr_available
        if 'qr_available' in ticket_data:
            value = ticket_data['qr_available']
            is_bool = isinstance(value, bool)
            results['qr_available'] = is_bool
            status = "✓" if is_bool else "❌"
            print(f"{status} qr_available: {value} (type: {type(value).__name__})")
            if not is_bool:
                print(f"   Expected: boolean, Got: {type(value).__name__}")
        else:
            results['qr_available'] = False
            print(f"❌ qr_available: MISSING")
        
        # Check qr_code_url
        if 'qr_code_url' in ticket_data:
            value = ticket_data['qr_code_url']
            is_valid = value is None or (isinstance(value, str) and value.startswith('http'))
            results['qr_code_url'] = is_valid
            status = "✓" if is_valid else "❌"
            print(f"{status} qr_code_url: {value} (type: {type(value).__name__})")
            if not is_valid:
                print(f"   Expected: null or string starting with 'http'")
        else:
            results['qr_code_url'] = False
            print(f"❌ qr_code_url: MISSING")
        
        # Check qr_code_available
        if 'qr_code_available' in ticket_data:
            value = ticket_data['qr_code_available']
            is_bool = isinstance(value, bool)
            results['qr_code_available'] = is_bool
            status = "✓" if is_bool else "❌"
            print(f"{status} qr_code_available: {value} (type: {type(value).__name__})")
            if not is_bool:
                print(f"   Expected: boolean, Got: {type(value).__name__}")
        else:
            results['qr_code_available'] = False
            print(f"❌ qr_code_available: MISSING")
        
        # Check existing fields
        print("\n" + "-"*70)
        print("EXISTING FIELD VERIFICATION")
        print("-"*70)
        
        required_fields = [
            'id', 'ticket_number', 'status', 'issued_at',
            'booking_id', 'booking_status', 'price',
            'event_id', 'event_name', 'venue_name', 'venue_city',
            'seat_row', 'seat_number', 'tier_name'
        ]
        
        for field in required_fields:
            if field in ticket_data:
                print(f"✓ {field}: present")
            else:
                print(f"❌ {field}: MISSING")
                results[field] = False
        
        return results

    def test_qr_code_endpoint(self, ticket_id: int) -> bool:
        """Test GET /api/customer/tickets/{ticket_id}/qr/"""
        print("\n" + "="*70)
        print(f"TEST 3: Get QR Code Image (ID: {ticket_id})")
        print("="*70)
        
        try:
            url = f"{self.base_url}/customer/tickets/{ticket_id}/qr/"
            response = self.session.get(url)
            
            print(f"Request: GET {url}")
            print(f"Status Code: {response.status_code}")
            
            if response.status_code == 404:
                print("⚠ QR Code not found (404)")
                print("   This is expected if no QR code has been generated")
                return True
            
            if response.status_code != 200:
                print(f"❌ FAILED: Expected 200 or 404, got {response.status_code}")
                return False
            
            content_type = response.headers.get('Content-Type', 'unknown')
            print(f"✓ Status Code: {response.status_code}")
            print(f"✓ Content-Type: {content_type}")
            print(f"✓ Content Length: {len(response.content)} bytes")
            
            if content_type.startswith('image/'):
                print("✓ Content-Type is an image")
                return True
            else:
                print(f"❌ Expected image/* content type, got {content_type}")
                return False
                
        except Exception as e:
            print(f"❌ ERROR: {e}")
            return False

def main():
    if not API_TOKEN:
        print("ERROR: API_TOKEN environment variable not set")
        print("\nUsage:")
        print("  export API_TOKEN='your_token_here'")
        print("  export API_BASE_URL='http://localhost:8000/api'  # optional")
        print("  python test_qr_api.py <ticket_id>")
        sys.exit(1)
    
    if len(sys.argv) < 2:
        print("Usage: python test_qr_api.py <ticket_id>")
        print("\nExample:")
        print("  python test_qr_api.py 1")
        sys.exit(1)
    
    ticket_id = int(sys.argv[1])
    
    tester = TicketAPITester(BASE_URL, API_TOKEN)
    
    # Run tests
    test_list = tester.test_list_tickets()
    test_detail = tester.test_ticket_detail(ticket_id)
    test_qr = tester.test_qr_code_endpoint(ticket_id)
    
    # Summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    print(f"List Tickets:    {'✓ PASS' if test_list else '❌ FAIL'}")
    print(f"Ticket Detail:   {'✓ PASS' if test_detail else '❌ FAIL'}")
    print(f"QR Code Endpoint: {'✓ PASS' if test_qr else '❌ FAIL'}")
    print("="*70)
    
    all_pass = test_list and test_detail and test_qr
    sys.exit(0 if all_pass else 1)

if __name__ == '__main__':
    main()
