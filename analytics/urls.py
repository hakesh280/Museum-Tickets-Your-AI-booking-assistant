from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='analytics_dashboard'),
    path('api/data/', views.analytics_data, name='analytics_data'),
]
