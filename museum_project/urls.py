from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import redirect

def root_redirect(request):
    return redirect('/accounts/login/')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('chat/', include('chatbot.urls')),
    path('tickets/', include('tickets.urls')),
    path('analytics/', include('analytics.urls')),
    path('i18n/', include('django.conf.urls.i18n')),
    path('', root_redirect),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)