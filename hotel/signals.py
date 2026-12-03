from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import UserProfile


@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    if created:
        role = 'MANAGER' if instance.is_superuser or instance.is_staff else 'GUEST'
        UserProfile.objects.get_or_create(user=instance, defaults={'role': role})
    else:
        UserProfile.objects.get_or_create(user=instance)
