from django.db import models
from django.contrib.auth.models import User
import uuid


class Exhibition(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField()
    start_date = models.DateField()
    end_date = models.DateField()
    location = models.CharField(max_length=200)
    capacity = models.PositiveIntegerField(default=100)
    image = models.ImageField(upload_to='exhibitions/', blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    def available_spots(self, date):
        booked = self.ticket_set.filter(visit_date=date, status__in=['confirmed', 'pending']).count()
        return self.capacity - booked


class TicketType(models.Model):
    CATEGORY_CHOICES = [
        ('adult', 'Adult'),
        ('child', 'Child (under 12)'),
        ('senior', 'Senior (60+)'),
        ('student', 'Student'),
        ('group', 'Group (10+)'),
        ('family', 'Family Pass'),
    ]
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f'{self.name} — ₹{self.price}'


class Booking(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending Payment'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
        ('used', 'Used'),
        ('refunded', 'Refunded'),
    ]
    booking_ref = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    visitor_name = models.CharField(max_length=200)
    visitor_email = models.EmailField()
    visitor_phone = models.CharField(max_length=20, blank=True)
    visit_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    stripe_payment_intent = models.CharField(max_length=200, blank=True)
    language = models.CharField(max_length=10, default='en')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    qr_code = models.ImageField(upload_to='qr_codes/', blank=True, null=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Booking {self.booking_ref} — {self.visitor_name}'

    @property
    def short_ref(self):
        return str(self.booking_ref)[:8].upper()


class Ticket(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='tickets')
    ticket_type = models.ForeignKey(TicketType, on_delete=models.PROTECT)
    exhibition = models.ForeignKey(Exhibition, on_delete=models.PROTECT, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)
    visit_date = models.DateField()
    visit_time = models.TimeField(null=True, blank=True)

    def subtotal(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f'{self.ticket_type.name} x{self.quantity}'


class ChatSession(models.Model):
    session_key = models.CharField(max_length=100, unique=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    language = models.CharField(max_length=10, default='en')
    booking = models.ForeignKey(Booking, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Session {self.session_key[:8]}'


class ChatMessage(models.Model):
    ROLE_CHOICES = [('user', 'User'), ('assistant', 'Assistant')]
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name='messages')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    content = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    intent = models.CharField(max_length=50, blank=True)  # e.g. 'book_ticket', 'check_availability'

    def __str__(self):
        return f'[{self.role}] {self.content[:50]}'
