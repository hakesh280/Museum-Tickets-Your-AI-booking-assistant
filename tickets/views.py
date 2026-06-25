from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from django.utils import timezone
from .models import Booking, Ticket
import stripe
import qrcode
import io
import json

stripe.api_key = settings.STRIPE_SECRET_KEY


def booking_list(request):
    """Show current user's bookings."""
    if request.user.is_authenticated:
        bookings = Booking.objects.filter(user=request.user)
        if not bookings.exists():
            # Also show bookings by email in case they were created without user link
            bookings = Booking.objects.all().order_by('-created_at')
    else:
        bookings = Booking.objects.filter(visitor_email=request.session.get('visitor_email', ''))
    return render(request, 'tickets/booking_list.html', {'bookings': bookings})

def booking_detail(request, booking_ref):
    booking = get_object_or_404(Booking, booking_ref=booking_ref)
    return render(request, 'tickets/booking_detail.html', {'booking': booking})


def booking_qr(request, booking_ref):
    """Generate and return a QR code image for the booking."""
    booking = get_object_or_404(Booking, booking_ref=booking_ref)
    data = f"MUSEUM-TICKET:{booking.booking_ref}:{booking.visitor_name}:{booking.visit_date}"
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill='black', back_color='white')
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    return HttpResponse(buffer.getvalue(), content_type='image/png')


def payment_page(request, booking_ref):
    """Stripe payment page for a pending booking."""
    booking = get_object_or_404(Booking, booking_ref=booking_ref, status='pending')

    if request.method == 'POST':
        try:
            intent = stripe.PaymentIntent.create(
                amount=int(booking.total_amount * 100),  # in paise/cents
                currency='inr',
                metadata={'booking_ref': str(booking.booking_ref)},
            )
            booking.stripe_payment_intent = intent['id']
            booking.save()
            return JsonResponse({'client_secret': intent['client_secret']})
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)

    return render(request, 'tickets/payment.html', {
        'booking': booking,
        'stripe_public_key': settings.STRIPE_PUBLIC_KEY,
    })


def payment_success(request):
    payment_intent_id = request.GET.get('payment_intent')
    if payment_intent_id:
        booking = Booking.objects.filter(stripe_payment_intent=payment_intent_id).first()
        if booking:
            booking.status = 'confirmed'
            booking.save()
            return render(request, 'tickets/payment_success.html', {'booking': booking})
    return redirect('booking_list')


@csrf_exempt
def stripe_webhook(request):
    """Handle Stripe webhook events."""
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, stripe.error.SignatureVerificationError):
        return HttpResponse(status=400)

    if event['type'] == 'payment_intent.succeeded':
        intent = event['data']['object']
        booking_ref = intent['metadata'].get('booking_ref')
        if booking_ref:
            Booking.objects.filter(booking_ref=booking_ref).update(status='confirmed')

    elif event['type'] == 'payment_intent.payment_failed':
        intent = event['data']['object']
        booking_ref = intent['metadata'].get('booking_ref')
        if booking_ref:
            Booking.objects.filter(booking_ref=booking_ref).update(status='cancelled')

    return HttpResponse(status=200)
