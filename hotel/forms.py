from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from .models import (
    UserProfile, Room, RoomType, Booking,
    BookingService, DocumentAttachment, Payment, Review
)

class UserSignupForm(forms.ModelForm):
    PUBLIC_ROLE_CHOICES = [
        ('GUEST', 'Guest'),
        ('STAFF', 'Hotel Staff'),
    ]
    password = forms.CharField(widget=forms.PasswordInput(attrs={'placeholder': 'Create password'}))
    confirm_password = forms.CharField(widget=forms.PasswordInput(attrs={'placeholder': 'Confirm password'}))
    role = forms.ChoiceField(choices=PUBLIC_ROLE_CHOICES, initial='GUEST')
    phone = forms.CharField(max_length=20, required=False, widget=forms.TextInput(attrs={'placeholder': '+91 9876543210'}))

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'password']

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('password') != cleaned_data.get('confirm_password'):
            raise ValidationError("Passwords do not match.")
        return cleaned_data


class ProfileUpdateForm(forms.ModelForm):
    first_name = forms.CharField(max_length=50, required=False)
    last_name = forms.CharField(max_length=50, required=False)
    email = forms.EmailField(required=True)

    class Meta:
        model = UserProfile
        fields = ['phone', 'avatar']


class RoomForm(forms.ModelForm):
    class Meta:
        model = Room
        fields = ['room_number', 'floor', 'room_type', 'status']


class BookingForm(forms.ModelForm):
    class Meta:
        model = Booking
        fields = ['room', 'check_in', 'check_out', 'guests_count']
        widgets = {
            'check_in': forms.DateInput(attrs={'type': 'date'}),
            'check_out': forms.DateInput(attrs={'type': 'date'}),
            'guests_count': forms.NumberInput(attrs={'min': 1, 'max': 20}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Show available rooms (plus the currently assigned room when editing an existing booking)
        qs = Room.objects.select_related('room_type').filter(status='AVAILABLE').order_by('room_number')
        if self.instance and self.instance.pk and self.instance.room:
            qs = (qs | Room.objects.select_related('room_type').filter(pk=self.instance.room.pk)).distinct().order_by('room_number')
        self.fields['room'].queryset = qs
        self.fields['room'].label_from_instance = (
            lambda obj: f"Suite {obj.room_number} — {obj.room_type.name} (Max {obj.room_type.max_occupancy} Guests)"
        )

    @staticmethod
    def suggest_rooms_for_guests(guests_count, exclude_room_id=None):
        available = list(
            Room.objects.select_related('room_type')
            .filter(status='AVAILABLE')
            .exclude(id=exclude_room_id)
            .order_by('room_type__max_occupancy', 'room_type__base_price', 'room_number')
        )
        if not available:
            return "No other suites are currently available."

        # 1. Check if a single available suite fits the entire party
        single_fits = [r for r in available if r.room_type.max_occupancy >= guests_count]
        if single_fits:
            best = single_fits[0]
            return (
                f"Suggested Single Suite: Suite {best.room_number} ({best.room_type.name}, "
                f"accommodates up to {best.room_type.max_occupancy} guests)."
            )

        # 2. Otherwise build a greedy combination of largest available suites
        by_cap_desc = sorted(
            available,
            key=lambda r: (-r.room_type.max_occupancy, r.room_type.base_price, r.room_number)
        )
        chosen = []
        covered = 0
        for r in by_cap_desc:
            chosen.append(r)
            covered += r.room_type.max_occupancy
            if covered >= guests_count:
                break

        if covered >= guests_count:
            combo_desc = " + ".join(
                f"Suite {r.room_number} ({r.room_type.name}, max {r.room_type.max_occupancy})"
                for r in chosen
            )
            return f"Suggested Suite Combination ({covered} total capacity): {combo_desc}."

        total_hotel_cap = sum(r.room_type.max_occupancy for r in available)
        return (
            f"Currently available suites have a combined maximum capacity of {total_hotel_cap} guests "
            f"across {len(available)} suite(s)."
        )

    def clean(self):
        cleaned_data = super().clean()
        room = cleaned_data.get('room')
        check_in = cleaned_data.get('check_in')
        check_out = cleaned_data.get('check_out')
        guests = cleaned_data.get('guests_count')

        if check_in and check_out and check_out <= check_in:
            raise ValidationError("Check-out date must be after check-in date.")

        if guests is not None and guests < 1:
            raise ValidationError("Number of guests must be at least 1.")

        if room and guests:
            max_cap = room.room_type.max_occupancy
            if guests > max_cap:
                suggestion = self.suggest_rooms_for_guests(guests, exclude_room_id=room.id)
                raise ValidationError(
                    f"Suite {room.room_number} ({room.room_type.name}) allows a maximum of {max_cap} guest(s), "
                    f"but you entered {guests}. {suggestion}"
                )
        return cleaned_data
    

class BookingServiceForm(forms.ModelForm):
    class Meta:
        model = BookingService
        fields = ['service', 'quantity']
        widgets = {
            'quantity': forms.NumberInput(attrs={'min': 1, 'max': 10}),
        }


class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model = DocumentAttachment
        fields = ['booking', 'title', 'doc_type', 'file']


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ['method', 'amount_paid']

class ReviewForm(forms.ModelForm):
    rating = forms.ChoiceField(
        choices=[(5, '5 Stars — Exceptional'), (4, '4 Stars — Very Good'), (3, '3 Stars — Good'), (2, '2 Stars — Fair'), (1, '1 Star — Poor')],
        widget=forms.Select()
    )

    class Meta:
        model = Review
        fields = ['room_type', 'rating', 'title', 'comment']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'Summarize your stay...'}),
            'comment': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Share details about the suite, service, and hospitality...'}),
        }