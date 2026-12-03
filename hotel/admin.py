from django.contrib import admin
from .models import (
    UserProfile, RoomType, Room, Service,
    Booking, BookingService, Payment, DocumentAttachment
)

admin.site.register(UserProfile)
admin.site.register(RoomType)
admin.site.register(Room)
admin.site.register(Service)
admin.site.register(Booking)
admin.site.register(BookingService)
admin.site.register(Payment)
admin.site.register(DocumentAttachment)
