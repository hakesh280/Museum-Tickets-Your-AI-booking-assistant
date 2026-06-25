from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_POST
import json
from .bot_engine import MuseumChatBot


def chat_view(request):
    if not request.session.session_key:
        request.session.create()
    return render(request, 'chatbot/chat.html')


@require_POST
def api_message(request):
    try:
        if not request.session.session_key:
            request.session.create()

        data = json.loads(request.body)
        message = data.get('message', '').strip()
        language = data.get('language', 'en')

        if not message:
            return JsonResponse({'text': 'Please type a message.'})

        bot = MuseumChatBot(request.session.session_key, django_session=request.session)
        if request.user.is_authenticated:
         bot.session.user = request.user
         bot.session.save()
        response = bot.process_message(message, language)
        return JsonResponse(response)

    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'text': f'Error: {str(e)}'}, status=500)