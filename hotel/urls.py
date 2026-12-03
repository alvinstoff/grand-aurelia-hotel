from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('rooms/', views.rooms_view, name='rooms'),
    path('rooms/track/<int:room_id>/', views.room_detail_track, name='room_track'),
    path('bookings/', views.bookings_view, name='bookings'),
    path('bookings/edit/<int:pk>/', views.booking_update, name='booking_edit'),
    path('bookings/delete/<int:pk>/', views.booking_delete, name='booking_delete'),
    path('bookings/<int:pk>/add-service/', views.add_booking_service, name='add_booking_service'),
    path('bookings/<int:pk>/pay/', views.record_payment, name='record_payment'),
    path('profile/', views.profile_view, name='profile'),
    path('documents/download/<int:doc_id>/', views.download_document, name='download_document'),
    path('set-currency/<str:currency_code>/', views.set_currency_cookie, name='set_currency'),
    path('experiences/', views.experiences_view, name='experiences'),
    path('reviews/', views.reviews_view, name='reviews'),
    path('bookings/<int:pk>/gateway/', views.payment_gateway_view, name='payment_gateway'),
    path('booking-services/<int:bs_id>/update/', views.booking_service_update, name='booking_service_update'),
    path('booking-services/<int:bs_id>/delete/', views.booking_service_delete, name='booking_service_delete'),

    # AJAX API Endpoint
    path('api/calculate-quote/', views.api_calculate_quote, name='api_calculate_quote'),

    # Standard Auth Endpoints
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
]
