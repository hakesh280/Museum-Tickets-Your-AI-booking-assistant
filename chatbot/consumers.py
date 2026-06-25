import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .bot_engine import MuseumChatBot


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.session_key = self.scope['session'].session_key or 'anon'
        self.bot = MuseumChatBot(self.session_key)
        await self.accept()
        # Send welcome message
        welcome = await database_sync_to_async(self.bot.get_welcome_message)()
        await self.send(text_data=json.dumps({
            'type': 'message',
            'role': 'assistant',
            'content': welcome,
        }))

    async def disconnect(self, close_code):
        pass

    async def receive(self, text_data):
        data = json.loads(text_data)
        user_message = data.get('message', '').strip()
        language = data.get('language', 'en')

        if not user_message:
            return

        # Send typing indicator
        await self.send(text_data=json.dumps({'type': 'typing'}))

        # Get bot response
        response = await database_sync_to_async(self.bot.process_message)(
            user_message, language
        )

        await self.send(text_data=json.dumps({
            'type': 'message',
            'role': 'assistant',
            'content': response.get('text', ''),
            'action': response.get('action'),
            'data': response.get('data'),
        }))
