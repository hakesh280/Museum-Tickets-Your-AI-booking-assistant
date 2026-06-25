import json
import re
from datetime import date, timedelta, datetime as dt
from decimal import Decimal
from django.conf import settings
from tickets.models import Exhibition, TicketType, Booking, Ticket, ChatSession, ChatMessage


WELCOME_MESSAGES = {
    'en': "👋 Welcome to the Museum Ticket Booking System! I can help you:\n• Book entry tickets\n• Reserve spots for exhibitions & shows\n• Check availability\n• Manage your bookings\n\nHow can I help you today?",
    'hi': "👋 संग्रहालय टिकट बुकिंग सिस्टम में आपका स्वागत है! मैं आपकी मदद कर सकता हूँ:\n• प्रवेश टिकट बुक करें\n• प्रदर्शनियों के लिए स्थान आरक्षित करें\n• उपलब्धता जांचें\n\nआज मैं आपकी कैसे मदद कर सकता हूँ?",
    'fr': "👋 Bienvenue au système de billetterie du musée! Je peux vous aider à:\n• Réserver des billets d'entrée\n• Réserver des places pour des expositions\n• Vérifier la disponibilité\n\nComment puis-je vous aider?",
    'es': "👋 ¡Bienvenido al sistema de venta de entradas del museo! Puedo ayudarle a:\n• Reservar entradas\n• Reservar lugares para exposiciones\n• Verificar disponibilidad\n\n¿Cómo puedo ayudarle hoy?",
    'de': "👋 Willkommen beim Museum-Ticketsystem! Ich kann Ihnen helfen:\n• Eintrittskarten buchen\n• Plätze für Ausstellungen reservieren\n• Verfügbarkeit prüfen\n\nWie kann ich Ihnen heute helfen?",
}

INTENTS = {
    'book_ticket': ['book', 'ticket', 'buy', 'purchase', 'entry', 'visit', 'reserve', 'booking', 'book a ticket'],
    'check_exhibition': ['exhibition', 'show', 'event', 'display', 'gallery', 'exhibit', 'exhibitions', 'what exhibitions'],
    'check_availability': ['available', 'availability', 'slot', 'date', 'when', 'schedule'],
    'pricing': ['price', 'cost', 'fee', 'charge', 'how much', 'rate', 'tariff', 'pricing', 'ticket prices', 'ticket price'],
    'my_bookings': ['my booking', 'my ticket', 'booking status', 'check booking', 'view booking', 'my bookings', 'my tickets', 'bookings', 'view my'],
    'cancel_booking': ['cancel', 'refund', 'cancellation'],
    'help': ['help', 'assist', 'what can you', 'options', 'menu'],
    'greeting': ['hello', 'hi', 'hey', 'good morning', 'good afternoon', 'namaste', 'bonjour', 'hola'],
}


class MuseumChatBot:
    def __init__(self, session_key, django_session=None):
        self.session_key = session_key
        self.session = self._get_or_create_session()
        self.django_session = django_session
        if django_session is not None:
            self.booking_state = django_session.get('booking_state', {})
        else:
            self.booking_state = {}

    def _get_or_create_session(self):
        session, _ = ChatSession.objects.get_or_create(session_key=self.session_key)
        return session

    def get_welcome_message(self):
        lang = self.session.language or 'en'
        return WELCOME_MESSAGES.get(lang, WELCOME_MESSAGES['en'])

    def _save_message(self, role, content, intent=''):
        ChatMessage.objects.create(
            session=self.session,
            role=role,
            content=content,
            intent=intent,
        )

    def _save_state(self):
        if self.django_session is not None:
            self.django_session['booking_state'] = self.booking_state

    def _detect_intent(self, message: str) -> str:
        msg_lower = message.lower().strip()

        # Check exact matches first
        exact_map = {
            'my bookings': 'my_bookings',
            'my tickets': 'my_bookings',
            'my booking': 'my_bookings',
            'my ticket': 'my_bookings',
            'cancel booking': 'cancel_booking',
            'cancel': 'cancel_booking',
            'book a ticket': 'book_ticket',
            'book ticket': 'book_ticket',
            'exhibitions': 'check_exhibition',
            'pricing': 'pricing',
            'ticket prices': 'pricing',
            'help': 'help',
            'hi': 'greeting',
            'hello': 'greeting',
        }
        if msg_lower in exact_map:
            return exact_map[msg_lower]

        # Then check keywords but in priority order
        priority_order = ['my_bookings', 'cancel_booking', 'check_exhibition', 'pricing', 'help', 'greeting', 'check_availability', 'book_ticket']
        for intent in priority_order:
            keywords = INTENTS[intent]
            if any(kw in msg_lower for kw in keywords):
                return intent

        return 'unknown'

    def _get_exhibitions(self):
        today = date.today()
        exhibitions = Exhibition.objects.filter(is_active=True, end_date__gte=today)
        if not exhibitions.exists():
            return "No exhibitions are currently running. General entry tickets are available."
        lines = ["🎨 **Current Exhibitions:**\n"]
        for ex in exhibitions:
            lines.append(f"• **{ex.name}**\n  {ex.description[:100]}...\n  📅 Until {ex.end_date.strftime('%d %b %Y')} | 📍 {ex.location}")
        return "\n".join(lines)

    def _get_ticket_prices(self):
        types = TicketType.objects.filter(is_active=True)
        if not types.exists():
            return "Ticket pricing information is not available right now."
        lines = ["🎫 **Ticket Prices:**\n"]
        for t in types:
            lines.append(f"• {t.name}: ₹{t.price}")
        lines.append("\nAll prices are in INR (Indian Rupees).")
        return "\n".join(lines)

    def _handle_booking_flow(self, message: str) -> dict:
        state = self.booking_state

        if state.get('step') == 'get_cancel_ref':
            ref = message.strip().lstrip('#').upper()
            try:
                booking = Booking.objects.get(booking_ref__icontains=ref[:8])
                if booking.status == 'confirmed':
                    booking.status = 'cancelled'
                    booking.save()
                    self.booking_state = {}
                    self._save_state()
                    return {'text': f"✅ Booking **#{booking.short_ref}** for **{booking.visitor_name}** on **{booking.visit_date.strftime('%d %b %Y')}** has been **cancelled** successfully."}
                elif booking.status == 'cancelled':
                    self.booking_state = {}
                    self._save_state()
                    return {'text': f"⚠️ Booking **#{booking.short_ref}** is already cancelled."}
                else:
                    self.booking_state = {}
                    self._save_state()
                    return {'text': f"⚠️ Booking **#{booking.short_ref}** has status **{booking.get_status_display()}** and cannot be cancelled right now."}
            except Booking.DoesNotExist:
                self.booking_state = {}
                self._save_state()
                return {'text': "❌ I couldn't find a booking with that reference number. Please check and try again."}

        if 'step' not in state:
            state['step'] = 'get_name'
            self._save_state()
            return {
                'text': "Great! Let's book your tickets. 😊\n\nFirst, what is your **full name**?",
                'action': 'booking_flow',
            }

        if state['step'] == 'get_name':
            state['visitor_name'] = message.strip()
            state['step'] = 'get_email'
            self._save_state()
            return {'text': f"Thanks, **{state['visitor_name']}**! What is your **email address**? (We'll send your ticket confirmation here)"}

        if state['step'] == 'get_email':
            email_pattern = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
            if not re.match(email_pattern, message.strip()):
                return {'text': "That doesn't look like a valid email. Please enter a valid email address (e.g. visitor@email.com)"}
            state['visitor_email'] = message.strip()
            state['step'] = 'get_date'
            self._save_state()
            tomorrow = (date.today() + timedelta(days=1)).strftime('%d %b %Y')
            return {'text': f"Perfect! What date would you like to **visit**?\n\nPlease enter a date (e.g. **{tomorrow}** or YYYY-MM-DD format)."}

        if state['step'] == 'get_date':
            try:
                import datetime
                visit_date = None
                clean_date = message.strip().title()
                for fmt in ['%Y-%m-%d', '%d %b %Y', '%d/%m/%Y', '%d-%m-%Y', '%d %B %Y']:
                    try:
                      visit_date = dt.strptime(clean_date, fmt).date()
                      break
                    except ValueError:
                     continue
                if visit_date is None:
                    raise ValueError("No format matched")
                if visit_date < date.today():
                    return {'text': "That date is in the past! Please enter a future date."}
                state['visit_date'] = visit_date.isoformat()
                state['step'] = 'get_ticket_type'
                types = TicketType.objects.filter(is_active=True)
                options = "\n".join([f"  {i+1}. {t.name} — ₹{t.price}" for i, t in enumerate(types)])
                state['ticket_types'] = [
    {'id': t.id, 'name': t.name, 'price': str(t.price)}
    for t in types
]
                self._save_state()
                return {'text': f"📅 Visit date set to **{visit_date.strftime('%d %b %Y')}**.\n\nWhat type of ticket do you need?\n\n{options}\n\nReply with the number (e.g. **1**)."}
            except (ValueError, TypeError):
                return {'text': "I couldn't understand that date. Please use format like **2026-07-15** or **15 Jul 2026**."}

        if state['step'] == 'get_ticket_type':
            try:
                idx = int(message.strip()) - 1
                ticket_type = state['ticket_types'][idx]
                state['ticket_type_id'] = ticket_type['id']
                state['ticket_type_name'] = ticket_type['name']
                state['unit_price'] = float(ticket_type['price'])
                state['step'] = 'get_quantity'
                self._save_state()
                return {'text': f"You selected **{ticket_type['name']}** at ₹{ticket_type['price']} each.\n\nHow many tickets do you need? (Max 10)"}
            except (ValueError, IndexError):
                return {'text': "Please enter a valid number from the list above."}

        if state['step'] == 'get_quantity':
            try:
                qty = int(message.strip())
                if qty < 1 or qty > 10:
                    return {'text': "Please enter a number between 1 and 10."}
                state['quantity'] = qty
                total = round(qty * state['unit_price'], 2)
                state['total'] = total
                state['step'] = 'confirm'
                self._save_state()
                return {
                    'text': (
                        f"📋 **Booking Summary:**\n\n"
                        f"👤 Name: {state['visitor_name']}\n"
                        f"📧 Email: {state['visitor_email']}\n"
                        f"📅 Date: {state['visit_date']}\n"
                        f"🎫 Ticket: {state['ticket_type_name']} × {qty}\n"
                        f"💰 Total: ₹{total}\n\n"
                        f"Shall I confirm this booking? Reply **yes** to proceed to payment or **no** to cancel."
                    )
                }
            except ValueError:
                return {'text': "Please enter a valid number."}

        if state['step'] == 'confirm':
            if message.strip().lower() in ['yes', 'y', 'confirm', 'ok', 'sure']:
                ticket_type = TicketType.objects.get(id=state['ticket_type_id'])
                booking = Booking.objects.create(
                    visitor_name=state['visitor_name'],
                    visitor_email=state['visitor_email'],
                    visit_date=date.fromisoformat(state['visit_date']),
                    total_amount=Decimal(str(state['total'])),
                    language=self.session.language or 'en',
                )
                Ticket.objects.create(
                    booking=booking,
                    ticket_type=ticket_type,
                    quantity=state['quantity'],
                    unit_price=Decimal(str(state['unit_price'])),
                    visit_date=date.fromisoformat(state['visit_date']),
                )
                self.session.booking = booking
                self.session.save()
                self.booking_state = {}
                self._save_state()
                return {
                    'text': (
                        f"✅ **Booking Created!**\n\n"
                        f"Your booking reference is **#{booking.short_ref}**\n\n"
                        f"Click below to complete your payment and receive your e-ticket."
                    ),
                    'action': 'payment_redirect',
                    'data': {'booking_ref': str(booking.booking_ref), 'short_ref': booking.short_ref},
                }
            else:
                self.booking_state = {}
                self._save_state()
                return {'text': "Booking cancelled. Is there anything else I can help you with?"}

        return {'text': "Something went wrong. Let's start over. Type **book** to begin."}

    def process_message(self, message: str, language: str = 'en') -> dict:
        if language != self.session.language:
            self.session.language = language
            self.session.save()

        self._save_message('user', message)
        intent = self._detect_intent(message)

        # Allow user to cancel booking flow anytime
        if self.booking_state:
            if message.strip().lower() in ['cancel', 'stop', 'reset', 'quit', 'exit', 'help']:
                self.booking_state = {}
                self._save_state()
            else:
                response = self._handle_booking_flow(message)
                self._save_message('assistant', response['text'], intent='booking_flow')
                return response

        if intent == 'greeting':
            text = self.get_welcome_message()
        elif intent == 'book_ticket':
            response = self._handle_booking_flow(message)
            self._save_message('assistant', response['text'], intent)
            return response
        elif intent == 'check_exhibition':
            text = self._get_exhibitions()
        elif intent == 'pricing':
            text = self._get_ticket_prices()
        elif intent == 'my_bookings':
            text = "To view your bookings, please visit the **My Tickets** page, or provide your booking reference number."
        elif intent == 'cancel_booking':
            self.booking_state = {'step': 'get_cancel_ref'}
            self._save_state()
            text = "To cancel a booking, please provide your **booking reference number** (e.g. #ABC12345) and I'll look it up for you."
        elif intent == 'help':
            text = (
                "🤖 **Here's what I can do:**\n\n"
                "• **Book tickets** — Say 'book ticket' or 'I want to visit'\n"
                "• **Exhibitions** — Say 'what exhibitions are on'\n"
                "• **Prices** — Say 'ticket prices' or 'how much'\n"
                "• **My bookings** — Say 'my bookings'\n"
                "• **Cancel** — Say 'cancel booking'\n\n"
                "You can also switch languages using the 🌐 button above."
            )
        else:
            text = (
                "I'm not sure I understood that. Here are some things you can ask:\n\n"
                "• **'Book a ticket'** to start booking\n"
                "• **'What exhibitions are on?'**\n"
                "• **'How much does a ticket cost?'**\n"
                "• **'Help'** to see all options"
            )

        self._save_message('assistant', text, intent)
        return {'text': text}