def hotel_session_context(request):
    # Track session visit count
    visits = request.session.get('visit_count', 0) + 1
    request.session['visit_count'] = visits

    # Track recently viewed room IDs in session
    recent_room_ids = request.session.get('recent_rooms', [])

    # Read currency preference from cookie
    preferred_currency = request.COOKIES.get('preferred_currency', 'INR')

    user_profile = None
    if request.user.is_authenticated:
        user_profile = getattr(request.user, 'profile', None)

    return {
        'session_visit_count': visits,
        'recent_room_ids': recent_room_ids,
        'preferred_currency': preferred_currency,
        'user_profile': user_profile,
    }
