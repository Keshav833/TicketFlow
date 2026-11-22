"""
Phase 3: Hardened Ticket Token Service

Implements JWT-based signed tickets with:
- HMAC-SHA256 signing for integrity
- Ticket claims (ticket_id, event_id, booking_id)
- Expiration validation
- Backward compatibility with UUID tokens
"""

import hmac
import hashlib
import json
import time
import uuid
from django.conf import settings
from base64 import urlsafe_b64encode, urlsafe_b64decode
from rest_framework.exceptions import ValidationError


class TokenSigningError(Exception):
    """Raised when token signing/verification fails"""
    pass


class TicketTokenService:
    """Service for creating and verifying signed ticket tokens"""

    # Token format: header.payload.signature
    # Similar to JWT but simplified for our use case
    ALGORITHM = 'HS256'
    TOKEN_EXPIRATION_DAYS = 365  # Tickets valid for 1 year

    @classmethod
    def _get_secret_key(cls):
        """Get signing key from Django settings"""
        if not hasattr(settings, 'TICKET_TOKEN_SECRET_KEY'):
            raise TokenSigningError(
                "TICKET_TOKEN_SECRET_KEY not configured in settings"
            )
        return settings.TICKET_TOKEN_SECRET_KEY.encode()

    @classmethod
    def _base64_url_encode(cls, data):
        """Encode bytes to base64url without padding"""
        return urlsafe_b64encode(data).decode('utf-8').rstrip('=')

    @classmethod
    def _base64_url_decode(cls, data):
        """Decode base64url with padding"""
        padding = 4 - len(data) % 4
        data += '=' * padding
        return urlsafe_b64decode(data.encode('utf-8'))

    @classmethod
    def generate_signed_token(cls, ticket_id, event_id, booking_id):
        """
        Generate a signed ticket token.

        Args:
            ticket_id (int): Ticket database ID
            event_id (int): Event database ID
            booking_id (int): Booking database ID

        Returns:
            str: Signed token in format header.payload.signature

        Raises:
            TokenSigningError: If signing fails
        """
        try:
            # Header
            header = {
                'alg': cls.ALGORITHM,
                'typ': 'TICKET',
                'v': 1,  # Version
            }

            # Payload with ticket claims
            now = int(time.time())
            payload = {
                'tid': ticket_id,  # Ticket ID
                'eid': event_id,   # Event ID
                'bid': booking_id,  # Booking ID
                'iat': now,  # Issued at
                'exp': now + (cls.TOKEN_EXPIRATION_DAYS * 86400),  # Expiration
            }

            # Encode header and payload
            header_encoded = cls._base64_url_encode(
                json.dumps(header, separators=(',', ':')).encode()
            )
            payload_encoded = cls._base64_url_encode(
                json.dumps(payload, separators=(',', ':')).encode()
            )

            # Create signature
            message = f"{header_encoded}.{payload_encoded}".encode()
            signature = hmac.new(
                cls._get_secret_key(),
                message,
                hashlib.sha256
            ).digest()
            signature_encoded = cls._base64_url_encode(signature)

            # Return full token
            return f"{header_encoded}.{payload_encoded}.{signature_encoded}"

        except Exception as e:
            raise TokenSigningError(f"Failed to generate token: {str(e)}")

    @classmethod
    def verify_and_extract(cls, token):
        """
        Verify a signed token and extract claims.

        Args:
            token (str): Signed token to verify

        Returns:
            dict: Decoded claims (tid, eid, bid, iat, exp)

        Raises:
            TokenSigningError: If token is invalid or expired
        """
        try:
            # Split token
            parts = token.split('.')
            if len(parts) != 3:
                raise TokenSigningError("Invalid token format")

            header_encoded, payload_encoded, signature_encoded = parts

            # Verify signature
            message = f"{header_encoded}.{payload_encoded}".encode()
            expected_signature = hmac.new(
                cls._get_secret_key(),
                message,
                hashlib.sha256
            ).digest()
            expected_signature_encoded = cls._base64_url_encode(expected_signature)

            if not hmac.compare_digest(signature_encoded, expected_signature_encoded):
                raise TokenSigningError("Invalid token signature")

            # Decode header and payload
            header = json.loads(cls._base64_url_decode(header_encoded))
            payload = json.loads(cls._base64_url_decode(payload_encoded))

            # Verify algorithm and type
            if header.get('alg') != cls.ALGORITHM:
                raise TokenSigningError(f"Unexpected algorithm: {header.get('alg')}")

            if header.get('typ') != 'TICKET':
                raise TokenSigningError(f"Unexpected token type: {header.get('typ')}")

            # Verify expiration
            now = int(time.time())
            if payload.get('exp', 0) < now:
                raise TokenSigningError("Token has expired")

            # Verify required claims
            required_claims = {'tid', 'eid', 'bid', 'iat', 'exp'}
            if not required_claims.issubset(payload.keys()):
                raise TokenSigningError("Missing required claims")

            return payload

        except TokenSigningError:
            raise
        except Exception as e:
            raise TokenSigningError(f"Failed to verify token: {str(e)}")

    @classmethod
    def is_uuid_token(cls, token):
        """Check if token is a UUID (legacy format)"""
        try:
            uuid.UUID(str(token))
            return True
        except (ValueError, AttributeError):
            return False

    @classmethod
    def is_signed_token(cls, token):
        """Check if token is a signed token (new format)"""
        if not isinstance(token, str):
            return False
        return token.count('.') == 2

    @classmethod
    def migrate_legacy_token(cls, ticket, new_token=None):
        """
        Migrate a ticket from UUID to signed token.

        Args:
            ticket: Ticket object
            new_token (str, optional): Pre-generated signed token. If None, generates one.

        Returns:
            str: The signed token
        """
        if ticket.token_type == ticket.TokenType.SIGNED:
            return ticket.signed_token

        if new_token is None:
            new_token = cls.generate_signed_token(
                ticket_id=ticket.id,
                event_id=ticket.booking_item.event_seat.event_id,
                booking_id=ticket.booking_item.booking_id
            )

        ticket.signed_token = new_token
        ticket.token_type = ticket.TokenType.SIGNED
        ticket.save(update_fields=['signed_token', 'token_type'])

        return new_token
