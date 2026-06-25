from django.shortcuts import render
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.db.models import Count, Sum, Avg
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone
from datetime import timedelta
from tickets.models import Booking, Ticket, ChatSession, ChatMessage, Exhibition


@staff_member_required
def dashboard(request):
    return render(request, 'analytics/dashboard.html')


@staff_member_required
def analytics_data(request):
    today = timezone.now().date()
    thirty_days_ago = today - timedelta(days=30)

    # Revenue overview
    total_revenue = Booking.objects.filter(status='confirmed').aggregate(Sum('total_amount'))['total_amount__sum'] or 0
    total_bookings = Booking.objects.filter(status='confirmed').count()
    pending_bookings = Booking.objects.filter(status='pending').count()
    today_revenue = Booking.objects.filter(
        status='confirmed', created_at__date=today
    ).aggregate(Sum('total_amount'))['total_amount__sum'] or 0

    # Daily bookings (last 30 days)
    daily_bookings = list(
        Booking.objects.filter(created_at__date__gte=thirty_days_ago)
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(count=Count('id'), revenue=Sum('total_amount'))
        .order_by('day')
    )
    for item in daily_bookings:
        item['day'] = item['day'].isoformat()
        item['revenue'] = float(item['revenue'] or 0)

    # Ticket type breakdown
    ticket_breakdown = list(
        Ticket.objects.values('ticket_type__name')
        .annotate(count=Sum('quantity'))
        .order_by('-count')
    )

    # Language distribution
    language_dist = list(
        Booking.objects.values('language')
        .annotate(count=Count('id'))
        .order_by('-count')
    )

    # Chat stats
    total_sessions = ChatSession.objects.count()
    avg_messages = ChatMessage.objects.values('session').annotate(c=Count('id')).aggregate(Avg('c'))['c__avg'] or 0

    # Top intents
    top_intents = list(
        ChatMessage.objects.filter(role='user', intent__gt='')
        .values('intent')
        .annotate(count=Count('id'))
        .order_by('-count')[:10]
    )

    return JsonResponse({
        'overview': {
            'total_revenue': float(total_revenue),
            'total_bookings': total_bookings,
            'pending_bookings': pending_bookings,
            'today_revenue': float(today_revenue),
        },
        'daily_bookings': daily_bookings,
        'ticket_breakdown': ticket_breakdown,
        'language_dist': language_dist,
        'chat_stats': {
            'total_sessions': total_sessions,
            'avg_messages_per_session': round(float(avg_messages), 1),
        },
        'top_intents': top_intents,
    })
