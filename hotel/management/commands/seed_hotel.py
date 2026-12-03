from datetime import date, timedelta
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from hotel.models import RoomType, Room, Service, Booking, BookingService, Payment


class Command(BaseCommand):
    help = 'Seeds initial Hotel Management data across all 7+ tables'

    def handle(self, *args, **kwargs):
        # Create Manager & Guest users
        manager, _ = User.objects.get_or_create(
            username='manager_admin',
            defaults={'email': 'manager@grandaurelia.com', 'first_name': 'Aarav', 'last_name': 'Sharma', 'is_staff': True}
        )
        manager.set_password('Manager@123')
        manager.save()
        manager.profile.role = 'MANAGER'
        manager.profile.phone = '+91 98450 11223'
        manager.profile.save()

        guest, _ = User.objects.get_or_create(
            username='guest_priya',
            defaults={'email': 'priya.guest@gmail.com', 'first_name': 'Priya', 'last_name': 'Nair'}
        )
        guest.set_password('Guest@123')
        guest.save()
        guest.profile.role = 'GUEST'
        guest.profile.phone = '+91 99001 44556'
        guest.profile.save()

        # Room Types
        deluxe, _ = RoomType.objects.get_or_create(
            name='Deluxe King Room',
            defaults={
                'base_price': 4500.00,
                'max_occupancy': 2,
                'description': 'Spacious king-bed suite with skyline views, rain shower, and work desk.',
                'amenities': 'King Bed, High-Speed Wi-Fi, 55" Smart TV, Breakfast Included',
                'image_url': 'https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=800&q=80'
            }
        )
        exec_suite, _ = RoomType.objects.get_or_create(
            name='Executive Suite',
            defaults={
                'base_price': 8200.00,
                'max_occupancy': 4,
                'description': 'Separate living lounge, panoramic balcony, butler service, and jacuzzi.',
                'amenities': 'Living Room, Jacuzzi, Lounge Access, Airport Transfer',
                'image_url': 'https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=800&q=80'
            }
        )
        presidential, _ = RoomType.objects.get_or_create(
            name='Presidential Penthouse',
            defaults={
                'base_price': 15000.00,
                'max_occupancy': 6,
                'description': 'Top-floor luxury residence with private dining room and terrace.',
                'amenities': '2 Bedrooms, Private Terrace, Personal Chef, Chauffeur',
                'image_url': 'https://images.unsplash.com/photo-1631049307264-da0ec9d70304?auto=format&fit=crop&w=800&q=80'
            }
        )

        # Rooms
        rooms_data = [
            ('101', 1, deluxe, 'AVAILABLE'),
            ('102', 1, deluxe, 'OCCUPIED'),
            ('201', 2, exec_suite, 'AVAILABLE'),
            ('202', 2, exec_suite, 'AVAILABLE'),
            ('301', 3, presidential, 'AVAILABLE'),
            ('302', 3, deluxe, 'MAINTENANCE'),
        ]
        created_rooms = {}
        for num, flr, rtype, st in rooms_data:
            r, _ = Room.objects.get_or_create(
                room_number=num,
                defaults={'floor': flr, 'room_type': rtype, 'status': st}
            )
            created_rooms[num] = r

        # Services with Eloquent Luxury Descriptions
        services_seed = [
            (
                'Ayurvedic Spa Session',
                'Wellness',
                2200.00,
                'Surrender to a 90-minute restorative ritual blending warm sandalwood and vetiver botanicals, tailored pressure-point therapy, and private cedarwood steam sanctuary access.'
            ),
            (
                'Airport Chauffeur Pickup',
                'Transport',
                1500.00,
                'Arrive in effortless serenity aboard a whisper-quiet luxury sedan, complete with uniformed meet-and-greet at Kempegowda International Airport, chilled towels, and artisanal refreshments.'
            ),
            (
                'Candlelight Dinner for Two',
                'Dining',
                3000.00,
                'An intimate five-course degustation curated by our Executive Chef beneath starlit courtyard lanterns, featuring seasonal heirloom ingredients, sommelier pairings, and dedicated butler service.'
            ),
        ]

        created_services = {}
        for s_name, s_cat, s_price, s_desc in services_seed:
            svc, _ = Service.objects.update_or_create(
                name=s_name,
                defaults={
                    'category': s_cat,
                    'price': s_price,
                    'description': s_desc,
                }
            )
            created_services[s_name] = svc
            
        # Sample Booking + Junction Table Records + Payment
        if not Booking.objects.exists():
            bk = Booking.objects.create(
                guest=guest.profile,
                room=created_rooms['102'],
                check_in=date.today(),
                check_out=date.today() + timedelta(days=3),
                guests_count=2,
                status='CHECKED_IN'
            )
            BookingService.objects.create(
                booking=bk,
                service=created_services['Ayurvedic Spa Session'],
                quantity=1,
                notes='Evening slot'
            )
            BookingService.objects.create(
                booking=bk,
                service=created_services['Airport Chauffeur Pickup'],
                quantity=1,
                notes='BLR Terminal 2'
            )
            Payment.objects.create(
                booking=bk,
                transaction_id='TXN-SEED9001',
                method='UPI',
                amount_paid=bk.total_amount
            )

        self.stdout.write(self.style.SUCCESS('Successfully seeded Grand Aurelia Hotel database!'))
