import uuid
from datetime import datetime
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, FileResponse, Http404
from django.db.models import Sum, Count
from decimal import Decimal
from datetime import date, timedelta


from .models import (
    UserProfile, RoomType, Room, Service,
    Booking, BookingService, Payment, DocumentAttachment, Review
)
from .forms import (
    UserSignupForm, ProfileUpdateForm, RoomForm,
    BookingForm, BookingServiceForm, DocumentUploadForm, PaymentForm, ReviewForm
)


def is_manager(user):
    return user.is_authenticated and hasattr(user, 'profile') and user.profile.role == 'MANAGER'


def is_staff_or_manager(user):
    return user.is_authenticated and hasattr(user, 'profile') and user.profile.role in ['STAFF', 'MANAGER']

def home(request):
    room_types = RoomType.objects.all()
    available_rooms = Room.objects.filter(status='AVAILABLE').select_related('room_type')
    services = Service.objects.all()

    recent_ids = request.session.get('recent_rooms', [])
    recent_rooms = Room.objects.filter(id__in=recent_ids).select_related('room_type')

    stats = {
        'total_rooms': Room.objects.count(),
        'available_rooms': available_rooms.count(),
        'total_bookings': Booking.objects.count(),
        'services_count': services.count(),
    }
    return render(request, 'home.html', {
        'room_types': room_types,
        'available_rooms': available_rooms[:6],
        'services': services,
        'recent_rooms': recent_rooms,
        'stats': stats,
    })


def rooms_view(request):
    rooms = Room.objects.select_related('room_type').all().order_by('room_number')
    room_types = RoomType.objects.all()
    room_form = RoomForm()

    if request.method == 'POST' and is_manager(request.user):
        room_form = RoomForm(request.POST)
        if room_form.is_valid():
            room_form.save()
            messages.success(request, "New room added successfully!")
            return redirect('rooms')

    return render(request, 'rooms.html', {
        'rooms': rooms,
        'room_types': room_types,
        'room_form': room_form,
        'user_is_manager': is_manager(request.user),
    })


def room_detail_track(request, room_id):
    room = get_object_or_404(Room, id=room_id)
    recent = request.session.get('recent_rooms', [])
    if room_id in recent:
        recent.remove(room_id)
    recent.insert(0, room_id)
    request.session['recent_rooms'] = recent[:4]
    messages.info(request, f"Room {room.room_number} ({room.room_type.name}) saved to your session history.")
    return redirect('rooms')


@login_required
def bookings_view(request):
    profile = request.user.profile
    staff_or_manager = is_staff_or_manager(request.user)

    if staff_or_manager:
        bookings = (
            Booking.objects.select_related('guest__user', 'room__room_type')
            .prefetch_related('booking_services__service')
            .all()
            .order_by('-created_at')
        )
    else:
        bookings = (
            Booking.objects.select_related('room__room_type')
            .prefetch_related('booking_services__service')
            .filter(guest=profile)
            .order_by('-created_at')
        )
        
    booking_form = BookingForm()
    service_form = BookingServiceForm()

    if request.method == 'POST' and 'create_booking' in request.POST:
        booking_form = BookingForm(request.POST)
        if booking_form.is_valid():
            booking = booking_form.save(commit=False)
            booking.guest = profile
            booking.save()
            booking.room.status = 'OCCUPIED'
            booking.room.save()
            messages.success(
                request,
                f"Reservation confirmed! Reference {booking.booking_code} for Suite {booking.room.room_number} "
                f"({booking.guests_count} guest(s), {booking.check_in} to {booking.check_out})."
            )
            return redirect('bookings')
        else:
            # Surface form validation errors (including room capacity & combination suggestions) at the top
            for err in booking_form.non_field_errors():
                messages.error(request, err)
            for field, errors in booking_form.errors.items():
                if field != '__all__':
                    for err in errors:
                        messages.error(request, f"{field.replace('_', ' ').title()}: {err}")
    
    if request.method == 'POST' and 'add_service' in request.POST:
        bk_id = request.POST.get('booking_id')
        target_booking = get_object_or_404(Booking, pk=bk_id)
        if not staff_or_manager and target_booking.guest != profile:
            messages.error(request, "You do not have permission to modify this reservation.")
            return redirect('bookings')

        service_form = BookingServiceForm(request.POST)
        if service_form.is_valid():
            svc = service_form.cleaned_data['service']
            qty = service_form.cleaned_data['quantity']
            notes = service_form.cleaned_data.get('notes', '')

            existing_bs = BookingService.objects.filter(booking=target_booking, service=svc).first()
            if existing_bs:
                existing_bs.quantity += qty
                if notes:
                    existing_bs.notes = notes
                existing_bs.save()
                messages.success(
                    request,
                    f"Updated '{svc.name}' to x{existing_bs.quantity} on {target_booking.booking_code}."
                )
            else:
                bs = service_form.save(commit=False)
                bs.booking = target_booking
                bs.save()
                messages.success(
                    request,
                    f"Added '{svc.name}' (x{bs.quantity}) to {target_booking.booking_code}."
                )
            return redirect('bookings')
        else:
            for err in service_form.non_field_errors():
                messages.error(request, err)
            for field, errors in service_form.errors.items():
                for err in errors:
                    messages.error(request, f"{field.replace('_', ' ').title()}: {err}")

    return render(request, 'bookings.html', {
        'bookings': bookings,
        'booking_form': booking_form,
        'service_form': service_form,
        'user_is_manager': staff_or_manager,
        'user_is_actual_manager': is_manager(request.user),
        'today': date.today(),
        'services': Service.objects.all(),
    })


@login_required
def booking_update(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if not is_staff_or_manager(request.user) and booking.guest != request.user.profile:
        messages.error(request, "You do not have permission to edit this reservation.")
        return redirect('bookings')

    old_room = booking.room

    if request.method == 'POST':
        form = BookingForm(request.POST, instance=booking)
        if form.is_valid():
            updated_booking = form.save()
            # Release the previous room if the guest switched suites or cancelled
            if old_room != updated_booking.room:
                old_room.status = 'AVAILABLE'
                old_room.save()
            if updated_booking.status == 'CANCELLED':
                updated_booking.room.status = 'AVAILABLE'
            else:
                updated_booking.room.status = 'OCCUPIED'
            updated_booking.room.save()

            messages.success(
                request,
                f"Reservation {updated_booking.booking_code} updated successfully "
                f"(Suite {updated_booking.room.room_number}, {updated_booking.guests_count} guest(s))."
            )
            return redirect('bookings')
        else:
            for err in form.non_field_errors():
                messages.error(request, err)
            for field, errors in form.errors.items():
                if field != '__all__':
                    for err in errors:
                        messages.error(request, f"{field.replace('_', ' ').title()}: {err}")
    else:
        form = BookingForm(instance=booking)

    return render(request, 'booking_edit.html', {
        'form': form,
        'booking': booking,
        'services': Service.objects.all().order_by('category', 'name'),
        'service_form': BookingServiceForm(),
    })


@login_required
def booking_delete(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if not is_staff_or_manager(request.user) and booking.guest != request.user.profile:
        messages.error(request, "Unauthorized action.")
        return redirect('bookings')

    if request.method == 'POST':
        room = booking.room
        room.status = 'AVAILABLE'
        room.save()
        code = booking.booking_code
        booking.delete()
        messages.warning(request, f"Booking {code} cancelled and deleted.")
    return redirect('bookings')


@login_required
def booking_check_in(request, pk):
    booking = get_object_or_404(
        Booking.objects.select_related('guest__user', 'room__room_type'),
        pk=pk
    )

    if not is_staff_or_manager(request.user):
        messages.error(request, "Only hotel staff or managers can check guests in.")
        return redirect('bookings')

    if request.method != 'POST':
        return redirect('bookings')

    if booking.status == 'CANCELLED':
        messages.error(request, f"Reservation {booking.booking_code} is cancelled and cannot be checked in.")
        return redirect('bookings')

    today = date.today()
    booked_nights = max(1, (booking.check_out - booking.check_in).days)
    is_early = today < booking.check_in
    is_late = today > booking.check_in
    is_off_schedule = is_early or is_late

    effective_start = min(booking.check_in, today) if is_late else booking.check_in
    effective_end = max(booking.check_out, today + timedelta(days=booked_nights)) if is_late else booking.check_out

    overlapping_bookings = (
        Booking.objects.filter(room=booking.room)
        .exclude(pk=booking.pk)
        .exclude(status='CANCELLED')
        .filter(check_in__lt=effective_end, check_out__gt=effective_start)
    )

    if overlapping_bookings.exists():
        conflict = overlapping_bookings.order_by('check_in').first()
        timing_label = "Early" if is_early else ("Late" if is_late else "Scheduled")
        messages.error(
            request,
            f"Cannot check in {booking.booking_code} ({timing_label} check-in): "
            f"Suite {booking.room.room_number} overlaps with {conflict.booking_code} "
            f"({conflict.check_in} to {conflict.check_out}). Guests must receive their full "
            f"{booked_nights}-night booked stay without overlap."
        )
        return redirect('bookings')

    if is_off_schedule:
        timing_label = "Early" if is_early else "Late"
        allow_override = request.POST.get('allow_off_schedule') == 'on'

        if not is_manager(request.user):
            messages.error(
                request,
                f"{timing_label} check-in detected for {booking.booking_code} "
                f"(Scheduled: {booking.check_in}, Today: {today}). "
                f"Only a Manager can approve {timing_label.lower()} check-in."
            )
            return redirect('bookings')

        if not allow_override:
            messages.warning(
                request,
                f"{timing_label} check-in detected for {booking.booking_code} "
                f"(Scheduled: {booking.check_in}, Today: {today}; booked stay: {booked_nights} night(s)). "
                f"No overlap found—check 'Approve {timing_label} Check-In' and click Check In again."
            )
            return redirect('bookings')

        if is_late:
            booking.check_out = today + timedelta(days=booked_nights)

    booking.status = 'CHECKED_IN'
    booking.save(update_fields=['status', 'check_out'])

    booking.room.status = 'OCCUPIED'
    booking.room.save(update_fields=['status'])

    messages.success(
        request,
        f"Guest checked in for {booking.booking_code} (Suite {booking.room.room_number}, "
        f"{booked_nights}-night stay through {booking.check_out})."
    )
    return redirect('bookings')


@login_required
def add_booking_service(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if request.method == 'POST':
        form = BookingServiceForm(request.POST)
        if form.is_valid():
            service = form.cleaned_data['service']
            qty = form.cleaned_data['quantity']
            notes = form.cleaned_data.get('notes', '')
            bs, created = BookingService.objects.get_or_create(
                booking=booking, service=service,
                defaults={'quantity': qty, 'notes': notes}
            )
            if not created:
                bs.quantity += qty
                bs.notes = notes or bs.notes
                bs.save()
            messages.success(request, f"Added {service.name} to {booking.booking_code}.")
    return redirect('bookings')


@login_required
def booking_service_update(request, bs_id):
    bs = get_object_or_404(BookingService.objects.select_related('booking__guest', 'service'), pk=bs_id)
    booking = bs.booking
    if not is_staff_or_manager(request.user) and booking.guest != request.user.profile:
        messages.error(request, "You do not have permission to modify services for this reservation.")
        return redirect('bookings')

    if request.method == 'POST':
        try:
            qty = int(request.POST.get('quantity', bs.quantity))
        except ValueError:
            qty = bs.quantity
        notes = request.POST.get('notes', '').strip()

        if qty <= 0:
            svc_name = bs.service.name
            bs.delete()
            messages.info(request, f"Removed '{svc_name}' from reservation {booking.booking_code}.")
        else:
            bs.quantity = qty
            bs.notes = notes
            bs.save()
            messages.success(
                request,
                f"Updated '{bs.service.name}' (x{bs.quantity}) on reservation {booking.booking_code}."
            )

    next_url = request.POST.get('next') or 'bookings'
    return redirect(next_url)


@login_required
def booking_service_delete(request, bs_id):
    bs = get_object_or_404(BookingService.objects.select_related('booking__guest', 'service'), pk=bs_id)
    booking = bs.booking
    if not is_staff_or_manager(request.user) and booking.guest != request.user.profile:
        messages.error(request, "You do not have permission to remove services from this reservation.")
        return redirect('bookings')

    if request.method == 'POST':
        svc_name = bs.service.name
        bs.delete()
        messages.info(request, f"Cancelled service '{svc_name}' from reservation {booking.booking_code}.")

    next_url = request.POST.get('next') or 'bookings'
    return redirect(next_url)


@login_required
def record_payment(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if request.method == 'POST':
        method = request.POST.get('method', 'UPI')
        Payment.objects.create(
            booking=booking,
            transaction_id=f"TXN-{uuid.uuid4().hex[:8].upper()}",
            method=method,
            amount_paid=booking.total_amount,
        )
        booking.status = 'CHECKED_IN'
        booking.save()
        messages.success(request, f"Payment recorded for {booking.booking_code}!")
    return redirect('bookings')


@login_required
def profile_view(request):
    profile = request.user.profile
    if request.method == 'POST' and 'update_profile' in request.POST:
        p_form = ProfileUpdateForm(request.POST, request.FILES, instance=profile)
        if p_form.is_valid():
            request.user.first_name = p_form.cleaned_data['first_name']
            request.user.last_name = p_form.cleaned_data['last_name']
            request.user.email = p_form.cleaned_data['email']
            request.user.save()
            p_form.save()
            messages.success(request, "Profile & avatar updated!")
            return redirect('profile')
    else:
        p_form = ProfileUpdateForm(instance=profile, initial={
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email,
        })

    if request.method == 'POST' and 'remove_avatar' in request.POST:
        if profile.avatar:
            profile.avatar.delete(save=True)
            messages.info(request, "Profile picture removed.")
        return redirect('profile')

    if request.method == 'POST' and 'upload_doc' in request.POST:
        d_form = DocumentUploadForm(request.POST, request.FILES)
        if d_form.is_valid():
            doc = d_form.save(commit=False)
            doc.uploaded_by = profile
            doc.save()
            messages.success(request, "Document uploaded successfully!")
            return redirect('profile')
    else:
        d_form = DocumentUploadForm()

    documents = DocumentAttachment.objects.all().order_by('-uploaded_at') if is_manager(request.user) else profile.documents.all().order_by('-uploaded_at')
    payments = Payment.objects.select_related('booking').all().order_by('-paid_at') if is_manager(request.user) else Payment.objects.filter(booking__guest=profile).order_by('-paid_at')

    return render(request, 'profile.html', {
        'p_form': p_form,
        'd_form': d_form,
        'documents': documents,
        'payments': payments,
        'user_is_manager': is_manager(request.user),
    })


@login_required
def download_document(request, doc_id):
    doc = get_object_or_404(DocumentAttachment, id=doc_id)
    if not doc.file:
        raise Http404("File not found")
    return FileResponse(doc.file.open('rb'), as_attachment=True, filename=doc.file.name.split('/')[-1])


@login_required
def payment_gateway_view(request, pk):
    booking = get_object_or_404(Booking.objects.select_related('guest__user', 'room__room_type'), pk=pk)
    if not is_staff_or_manager(request.user) and booking.guest != request.user.profile:
        messages.error(request, "You do not have permission to settle this reservation.")
        return redirect('bookings')

    method_choices = list(Payment._meta.get_field('method').choices)
    valid_methods = {code for code, _ in method_choices}

    existing_paid = sum(p.amount_paid for p in booking.payments.filter(is_verified=True))
    remaining_due = max(Decimal('0.00'), booking.total_amount - existing_paid)
    charge_amount = remaining_due if remaining_due > 0 else booking.total_amount

    if request.method == 'POST':
        method = request.POST.get('method', 'UPI')
        if method not in valid_methods:
            method = next(iter(valid_methods), 'UPI')

        txn_id = f"TXN-GA-{uuid.uuid4().hex[:8].upper()}"
        Payment.objects.create(
            booking=booking,
            transaction_id=txn_id,
            method=method,
            amount_paid=charge_amount,
            is_verified=True,
        )

        booking.status = 'CONFIRMED'
        booking.save(update_fields=['status'])

        guest_profile = booking.guest
        guest_profile.loyalty_points += 50
        guest_profile.save(update_fields=['loyalty_points'])

        messages.success(
            request,
            f"Payment verified ({txn_id} via {method}). Reservation {booking.booking_code} is now CONFIRMED!"
        )
        return redirect('bookings')

    upi_payload = (
        f"upi://pay?pa=grandaurelia@okaxis&pn=Grand%20Aurelia%20Hotels"
        f"&tr={booking.booking_code}&am={charge_amount}&cu=INR"
    )

    return render(request, 'payment_gateway.html', {
        'booking': booking,
        'charge_amount': charge_amount,
        'already_paid': existing_paid,
        'remaining_due': remaining_due,
        'upi_payload': upi_payload,
        'method_choices': method_choices,
    })


def set_currency_cookie(request, currency_code):
    response = redirect(request.META.get('HTTP_REFERER', 'home'))
    if currency_code in ['INR', 'USD']:
        response.set_cookie('preferred_currency', currency_code, max_age=30 * 24 * 3600)
        messages.info(request, f"Currency cookie set to {currency_code}.")
    return response


# AJAX / Fetch API Endpoint (Full Stack Requirement)
def api_calculate_quote(request):
    room_id = request.GET.get('room_id')
    check_in_str = request.GET.get('check_in')
    check_out_str = request.GET.get('check_out')
    currency = request.COOKIES.get('preferred_currency', 'INR').upper()
    usd_rate = Decimal('92.08')

    if not (room_id and check_in_str and check_out_str):
        return JsonResponse({'error': 'Missing parameters'}, status=400)

    try:
        room = Room.objects.select_related('room_type').get(id=room_id)
        d1 = date.fromisoformat(check_in_str)
        d2 = date.fromisoformat(check_out_str)
        nights = (d2 - d1).days
        if nights <= 0:
            return JsonResponse({'error': 'Check-out date must be after check-in date.'}, status=400)

        rate_inr = room.room_type.base_price
        total_inr = rate_inr * nights

        if currency == 'USD':
            rate_display = f"${(rate_inr / usd_rate):,.2f}"
            total_display = f"${(total_inr / usd_rate):,.2f}"
        else:
            rate_display = f"₹{rate_inr:,.2f}"
            total_display = f"₹{total_inr:,.2f}"

        return JsonResponse({
            'room_number': room.room_number,
            'room_type': room.room_type.name,
            'nights': nights,
            'currency': currency,
            'rate_formatted': rate_display,
            'total_formatted': total_display,
        })
    except Room.DoesNotExist:
        return JsonResponse({'error': 'Room not found.'}, status=404)
    except ValueError:
        return JsonResponse({'error': 'Invalid date format.'}, status=400)
    

# Authentication Views (Lab 5)
def signup_view(request):
    if request.method == 'POST':
        form = UserSignupForm(request.POST)
        if form.is_valid():
            selected_role = form.cleaned_data['role']
            if selected_role not in ['GUEST', 'STAFF']:
                selected_role = 'GUEST'
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.save()
            profile = user.profile
            profile.role = selected_role
            profile.phone = form.cleaned_data['phone']
            profile.save()
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            messages.success(request, f"Welcome {user.username}! Registered as {profile.get_role_display()}.")
            return redirect('home')
    else:
        form = UserSignupForm()
    return render(request, 'auth/signup.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        username_or_email = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username_or_email, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f"Welcome back, {user.username}!")
            return redirect('home')
        else:
            messages.error(request, "Invalid credentials. Try again or sign in with Google.")
    return render(request, 'auth/login.html')


def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect('home')


def experiences_view(request):
    services = Service.objects.all().order_by('category', 'name')
    categories = Service.objects.values_list('category', flat=True).distinct()
    return render(request, 'experiences.html', {
        'services': services,
        'categories': categories,
    })


def reviews_view(request):
    reviews = Review.objects.select_related('guest__user', 'room_type').all()
    room_types = RoomType.objects.all().order_by('name')

    # Handle new review submission
    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.error(request, "Please sign in to submit a guest review.")
            return redirect('login')
        form = ReviewForm(request.POST)
        if form.is_valid():
            rev = form.save(commit=False)
            rev.guest = request.user.profile
            rev.rating = int(form.cleaned_data['rating'])
            rev.save()
            messages.success(request, "Thank you! Your review has been published.")
            return redirect('reviews')
    else:
        form = ReviewForm()

    # Filtering parameters (GET)
    selected_type = request.GET.get('room_type', '').strip()
    min_rating = request.GET.get('min_rating', '').strip()
    search_q = request.GET.get('q', '').strip()
    sort_by = request.GET.get('sort', 'newest').strip()

    if selected_type:
        reviews = reviews.filter(room_type__id=selected_type)
    if min_rating.isdigit():
        reviews = reviews.filter(rating__gte=int(min_rating))
    if search_q:
        reviews = reviews.filter(title__icontains=search_q) | reviews.filter(comment__icontains=search_q)

    # Sorting options
    sort_map = {
        'newest': '-created_at',
        'oldest': 'created_at',
        'rating_high': '-rating',
        'rating_low': 'rating',
    }
    reviews = reviews.order_by(sort_map.get(sort_by, '-created_at'))

    return render(request, 'reviews.html', {
        'reviews': reviews,
        'room_types': room_types,
        'form': form,
        'selected_type': selected_type,
        'min_rating': min_rating,
        'search_q': search_q,
        'sort_by': sort_by,
    })