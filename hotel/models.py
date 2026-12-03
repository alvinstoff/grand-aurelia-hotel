import uuid
from django.db import models
from django.contrib.auth.models import User
from django.db.models import Q, F
from django.core.validators import MinValueValidator
from decimal import Decimal

# Table 1: UserProfile (1-to-1 with User, stores RBAC role & Profile Picture - Lab 5 & 8)
class UserProfile(models.Model):
    ROLE_CHOICES = [
        ('GUEST', 'Guest'),
        ('STAFF', 'Hotel Staff'),
        ('MANAGER', 'Hotel Manager'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=15, choices=ROLE_CHOICES, default='GUEST')
    phone = models.CharField(max_length=20, blank=True, default='')
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    loyalty_points = models.PositiveIntegerField(default=100)

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"


# Table 2: RoomType (Category master table)
class RoomType(models.Model):
    name = models.CharField(max_length=80, unique=True)
    base_price = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(100)]
    )
    max_occupancy = models.PositiveSmallIntegerField(default=2)
    description = models.TextField()
    amenities = models.CharField(max_length=255, default='Free Wi-Fi, Air Conditioning, Smart TV')
    image_url = models.URLField(
        default='https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=800&q=80'
    )

    class Meta:
        constraints = [
            models.CheckConstraint(check=Q(base_price__gt=0), name='roomtype_price_positive'),
            models.CheckConstraint(check=Q(max_occupancy__gte=1), name='roomtype_occupancy_min_1'),
        ]

    def __str__(self):
        return f"{self.name} (₹{self.base_price}/night)"


# Table 3: Room (Many-to-1 with RoomType)
class Room(models.Model):
    STATUS_CHOICES = [
        ('AVAILABLE', 'Available'),
        ('OCCUPIED', 'Occupied'),
        ('MAINTENANCE', 'Under Maintenance'),
    ]
    room_number = models.CharField(max_length=10, unique=True)
    floor = models.PositiveSmallIntegerField(default=1)
    room_type = models.ForeignKey(RoomType, on_delete=models.CASCADE, related_name='rooms')
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='AVAILABLE')

    def __str__(self):
        return f"Room {self.room_number} - {self.room_type.name}"


# Table 4: Service (Addon services master table)
class Service(models.Model):
    name = models.CharField(max_length=100, unique=True)
    category = models.CharField(max_length=50, default='Hospitality')
    price = models.DecimalField(max_digits=8, decimal_places=2, default=500.00)
    description = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(check=Q(price__gte=0), name='service_price_non_negative'),
        ]

    @property
    def display_image(self):
        from django.templatetags.static import static
        cat = (self.category or '').lower()
        name_l = (self.name or '').lower()
        
        if 'spa' in cat or 'wellness' in cat or 'spa' in name_l:
            # Point to your local saved file
            return static('images/experiences/spa_experience.jpg')
        
        if 'transport' in cat or 'airport' in name_l or 'chauffeur' in name_l:
            return static('images/experiences/chauffeur_pickup.jpg')
        
        if 'dining' in cat or 'dinner' in name_l:
            return static('images/experiences/candlelight_dinner.jpg')
            
        # Fallback generic image if no specific match is found
        return static('images/experiences/placeholder_luxury.jpg')


# Table 5: Booking (Many-to-1 with UserProfile and Room; M2M with Service via BookingService)
class Booking(models.Model):
    BOOKING_STATUS = [
        ('CONFIRMED', 'Confirmed'),
        ('CHECKED_IN', 'Checked In'),
        ('CHECKED_OUT', 'Checked Out'),
        ('CANCELLED', 'Cancelled'),
    ]
    booking_code = models.CharField(max_length=12, unique=True, editable=False)
    guest = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name='bookings')
    room = models.ForeignKey(Room, on_delete=models.PROTECT, related_name='bookings')
    check_in = models.DateField()
    check_out = models.DateField()
    guests_count = models.PositiveSmallIntegerField(default=1)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=15, choices=BOOKING_STATUS, default='CONFIRMED')
    services = models.ManyToManyField(Service, through='BookingService', related_name='bookings')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(check_out__gt=F('check_in')),
                name='booking_checkout_after_checkin'
            ),
            models.CheckConstraint(
                check=Q(total_amount__gte=0),
                name='booking_total_non_negative'
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.booking_code:
            self.booking_code = f"BK-{uuid.uuid4().hex[:6].upper()}"
        nights = max((self.check_out - self.check_in).days, 1)
        room_cost = Decimal(str(self.room.room_type.base_price)) * nights
        if self.pk:
            service_cost = sum((Decimal(str(bs.subtotal)) for bs in self.booking_services.all()), Decimal('0.00'))
        else:
            service_cost = Decimal('0.00')
        self.total_amount = room_cost + service_cost
        super().save(*args, **kwargs)

    @property
    def nights(self):
        return max((self.check_out - self.check_in).days, 1)

    def __str__(self):
        return f"{self.booking_code} | {self.guest.user.username} | Room {self.room.room_number}"
    
    def recalculate_total(self):
        nights = max(1, (self.check_out - self.check_in).days)
        room_cost = self.room.room_type.base_price * nights
        services_cost = sum(bs.subtotal for bs in self.booking_services.all())
        self.total_amount = room_cost + services_cost
        self.save(update_fields=['total_amount'])


# Table 6: BookingService (Explicit Junction Table resolving M2M between Booking and Service)
class BookingService(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='booking_services')
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name='service_bookings')
    quantity = models.PositiveSmallIntegerField(default=1)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.CharField(max_length=200, blank=True, default='')

    class Meta:
        unique_together = ('booking', 'service')

    def save(self, *args, **kwargs):
        self.subtotal = self.service.price * self.quantity
        super().save(*args, **kwargs)
        self.booking.recalculate_total()

    def delete(self, *args, **kwargs):
        booking = self.booking
        super().delete(*args, **kwargs)
        booking.recalculate_total()

    def __str__(self):
        return f"{self.booking.booking_code} - {self.service.name} (x{self.quantity})"


# Table 7: Payment (1-to-1 / Many-to-1 Financial Record)
class Payment(models.Model):
    PAYMENT_METHODS = [
        ('UPI', 'UPI / QR'),
        ('CARD', 'Credit / Debit Card'),
        ('CASH', 'Cash at Desk'),
    ]
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='payments')
    transaction_id = models.CharField(max_length=25, unique=True)
    method = models.CharField(max_length=10, choices=PAYMENT_METHODS, default='UPI')
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    is_verified = models.BooleanField(default=True)
    paid_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.transaction_id} - ₹{self.amount_paid}"


# Table 8: DocumentAttachment (File Upload & Download - Lab 6)
class DocumentAttachment(models.Model):
    DOC_TYPES = [
        ('ID_PROOF', 'Guest ID Proof'),
        ('INVOICE', 'Booking Invoice / Receipt'),
        ('BROCHURE', 'Hotel Policy / Brochure'),
    ]
    uploaded_by = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name='documents')
    booking = models.ForeignKey(Booking, on_delete=models.SET_NULL, null=True, blank=True, related_name='documents')
    title = models.CharField(max_length=120)
    doc_type = models.CharField(max_length=20, choices=DOC_TYPES, default='ID_PROOF')
    file = models.FileField(upload_to='hotel_documents/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} ({self.get_doc_type_display()})"


# Table 9: Review (Guest ratings & reviews per RoomType / Booking)
class Review(models.Model):
    guest = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name='reviews')
    room_type = models.ForeignKey(RoomType, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField(default=5)
    title = models.CharField(max_length=120)
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                check=Q(rating__gte=1) & Q(rating__lte=5),
                name='review_rating_between_1_and_5'
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.rating}/5) - {self.room_type.name}"