from django.contrib import admin
from .models import Exhibition, TicketType, Booking, Ticket, ChatSession, ChatMessage


@admin.register(Exhibition)
class ExhibitionAdmin(admin.ModelAdmin):
    list_display = ['name', 'start_date', 'end_date', 'capacity', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name']


@admin.register(TicketType)
class TicketTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'price', 'is_active']
    list_filter = ['category', 'is_active']


class TicketInline(admin.TabularInline):
    model = Ticket
    extra = 0
    readonly_fields = ['subtotal']


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ['short_ref', 'visitor_name', 'visitor_email', 'visit_date', 'status', 'total_amount', 'created_at']
    list_filter = ['status', 'visit_date']
    search_fields = ['visitor_name', 'visitor_email', 'booking_ref']
    readonly_fields = ['booking_ref', 'created_at', 'updated_at']
    inlines = [TicketInline]


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ['session_key', 'user', 'language', 'created_at']


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ['session', 'role', 'content', 'intent', 'timestamp']
    list_filter = ['role', 'intent']
