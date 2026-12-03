"""
Phase 4.3: Analytics service for session booking metrics.

Provides conversion rates, revenue tracking, and trend analysis for holds and bookings.
"""

from decimal import Decimal
from django.utils import timezone
from django.db.models import Count, Sum, F, Q, Avg
from datetime import timedelta, datetime

from .models import SessionHold, SessionBookingItem, Booking


class HoldAnalytics:
    """Compute hold-to-booking conversion metrics and trends."""
    
    @staticmethod
    def get_metrics(session_id=None, event_id=None, time_range='24h'):
        """
        Get aggregated metrics for session holds and conversions.
        
        Args:
            session_id: Filter to specific session (optional)
            event_id: Filter to specific event (optional)
            time_range: '24h', '7d', '30d', 'all' (default: 24h)
        
        Returns:
            {
                'total_holds': 150,
                'converted_holds': 125,
                'expired_holds': 20,
                'cancelled_holds': 5,
                'conversion_rate': 0.833,
                'expiry_rate': 0.133,
                'cancellation_rate': 0.033,
                'average_hold_duration_seconds': 480,
                'revenue': Decimal('62500.00'),
                'holds_by_hour': [...],
            }
        """
        # Calculate time range
        now = timezone.now()
        if time_range == '24h':
            start_time = now - timedelta(hours=24)
        elif time_range == '7d':
            start_time = now - timedelta(days=7)
        elif time_range == '30d':
            start_time = now - timedelta(days=30)
        else:  # 'all'
            start_time = None
        
        # Build filters
        filters = {'created_at__gte': start_time} if start_time else {}
        
        if session_id:
            filters['session_seat__session_id'] = session_id
        
        if event_id:
            filters['session_seat__session__event_id'] = event_id
        
        # Count holds by status
        total_holds = SessionHold.objects.filter(**filters).count()
        converted_holds = SessionHold.objects.filter(**filters, status=SessionHold.Status.CONVERTED).count()
        expired_holds = SessionHold.objects.filter(**filters, status=SessionHold.Status.EXPIRED).count()
        cancelled_holds = SessionHold.objects.filter(**filters, status=SessionHold.Status.CANCELLED).count()
        
        # Calculate rates
        conversion_rate = converted_holds / total_holds if total_holds > 0 else 0
        expiry_rate = expired_holds / total_holds if total_holds > 0 else 0
        cancellation_rate = cancelled_holds / total_holds if total_holds > 0 else 0
        
        # Average hold duration (for completed holds)
        avg_duration = SessionHold.objects.filter(
            **filters,
            status__in=[SessionHold.Status.EXPIRED, SessionHold.Status.CONVERTED]
        ).annotate(
            duration_seconds=F('expires_at') - F('created_at')
        ).aggregate(avg=Avg('duration_seconds'))
        
        avg_duration_seconds = avg_duration['avg'].total_seconds() if avg_duration['avg'] else 0
        
        # Revenue from converted holds
        revenue = SessionBookingItem.objects.filter(
            **filters,
            session_seat__holds__status=SessionHold.Status.CONVERTED
        ).aggregate(total=Sum('price'))['total'] or Decimal('0.00')
        
        # Holds by hour
        holds_by_hour = HoldAnalytics._get_holds_by_hour(filters)
        
        return {
            'total_holds': total_holds,
            'converted_holds': converted_holds,
            'expired_holds': expired_holds,
            'cancelled_holds': cancelled_holds,
            'conversion_rate': round(conversion_rate, 3),
            'expiry_rate': round(expiry_rate, 3),
            'cancellation_rate': round(cancellation_rate, 3),
            'average_hold_duration_seconds': int(avg_duration_seconds),
            'revenue': str(revenue),
            'holds_by_hour': holds_by_hour,
        }
    
    @staticmethod
    def _get_holds_by_hour(filters):
        """Get hold counts and conversion rate by hour."""
        from django.db.models.functions import TruncHour
        
        holds = SessionHold.objects.filter(**filters).annotate(
            hour=TruncHour('created_at')
        ).values('hour').annotate(
            holds=Count('id'),
            conversions=Count('id', filter=Q(status=SessionHold.Status.CONVERTED))
        ).order_by('hour')
        
        result = []
        for hold in holds:
            if hold['hour']:
                conversion_rate = hold['conversions'] / hold['holds'] if hold['holds'] > 0 else 0
                result.append({
                    'hour': hold['hour'].isoformat(),
                    'holds': hold['holds'],
                    'conversions': hold['conversions'],
                    'conversion_rate': round(conversion_rate, 3),
                })
        
        return result
    
    @staticmethod
    def get_trends(session_id=None, event_id=None, days=30):
        """
        Get daily trends for the past N days.
        
        Args:
            session_id: Filter to specific session (optional)
            event_id: Filter to specific event (optional)
            days: Number of days to trend (default: 30)
        
        Returns:
            {
                'daily_hold_counts': [
                    {'date': '2026-11-20', 'holds': 150, 'conversions': 125, 'rate': 0.833}
                ],
                'daily_revenue': [
                    {'date': '2026-11-20', 'revenue': '62500.00'}
                ],
            }
        """
        from django.db.models.functions import TruncDate
        
        now = timezone.now()
        start_time = now - timedelta(days=days)
        
        # Build filters
        filters = {'created_at__gte': start_time}
        
        if session_id:
            filters['session_seat__session_id'] = session_id
        
        if event_id:
            filters['session_seat__session__event_id'] = event_id
        
        # Daily hold counts
        daily_holds = SessionHold.objects.filter(**filters).annotate(
            date=TruncDate('created_at')
        ).values('date').annotate(
            holds=Count('id'),
            conversions=Count('id', filter=Q(status=SessionHold.Status.CONVERTED))
        ).order_by('date')
        
        daily_hold_counts = []
        for hold in daily_holds:
            if hold['date']:
                conversion_rate = hold['conversions'] / hold['holds'] if hold['holds'] > 0 else 0
                daily_hold_counts.append({
                    'date': hold['date'].isoformat(),
                    'holds': hold['holds'],
                    'conversions': hold['conversions'],
                    'conversion_rate': round(conversion_rate, 3),
                })
        
        # Daily revenue
        booking_filters = filters.copy()
        booking_filters['session_seat__holds__status'] = SessionHold.Status.CONVERTED
        
        daily_revenue = SessionBookingItem.objects.filter(**booking_filters).annotate(
            date=TruncDate('created_at')
        ).values('date').annotate(
            revenue=Sum('price')
        ).order_by('date')
        
        daily_revenue_list = []
        for revenue in daily_revenue:
            if revenue['date']:
                daily_revenue_list.append({
                    'date': revenue['date'].isoformat(),
                    'revenue': str(revenue['revenue'] or Decimal('0.00')),
                })
        
        return {
            'daily_hold_counts': daily_hold_counts,
            'daily_revenue': daily_revenue_list,
        }
    
    @staticmethod
    def get_session_comparison(event_id, days=30):
        """
        Compare metrics across all sessions in an event.
        
        Args:
            event_id: ID of the event
            days: Number of days to include (default: 30)
        
        Returns:
            {
                'sessions': [
                    {
                        'session_id': 1,
                        'session_name': 'Main Hall - 7:00 PM',
                        'total_holds': 150,
                        'converted_holds': 125,
                        'conversion_rate': 0.833,
                        'revenue': '62500.00'
                    }
                ]
            }
        """
        from django.db.models.functions import TruncDate
        
        now = timezone.now()
        start_time = now - timedelta(days=days)
        
        sessions = SessionHold.objects.filter(
            created_at__gte=start_time,
            session_seat__session__event_id=event_id
        ).values('session_seat__session_id').annotate(
            session_name=F('session_seat__session__name'),
            total_holds=Count('id'),
            converted_holds=Count('id', filter=Q(status=SessionHold.Status.CONVERTED))
        ).order_by('-converted_holds')
        
        result = []
        for session in sessions:
            conversion_rate = (
                session['converted_holds'] / session['total_holds']
                if session['total_holds'] > 0
                else 0
            )
            
            # Get revenue for this session
            revenue = SessionBookingItem.objects.filter(
                session_seat__session_id=session['session_seat__session_id'],
                session_seat__holds__status=SessionHold.Status.CONVERTED,
                created_at__gte=start_time
            ).aggregate(total=Sum('price'))['total'] or Decimal('0.00')
            
            result.append({
                'session_id': session['session_seat__session_id'],
                'session_name': session['session_name'],
                'total_holds': session['total_holds'],
                'converted_holds': session['converted_holds'],
                'conversion_rate': round(conversion_rate, 3),
                'revenue': str(revenue),
            })
        
        return {'sessions': result}
