from django.urls import path
from . import views

urlpatterns = [
    path('', views.booking_list, name='booking_list'),
    path('booking/<uuid:booking_ref>/', views.booking_detail, name='booking_detail'),
    path('booking/<uuid:booking_ref>/qr/', views.booking_qr, name='booking_qr'),
    path('payment/<uuid:booking_ref>/', views.payment_page, name='payment_page'),
    path('payment/success/', views.payment_success, name='payment_success'),
    path('webhook/stripe/', views.stripe_webhook, name='stripe_webhook'),
]
