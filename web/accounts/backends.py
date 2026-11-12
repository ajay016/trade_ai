from django.contrib.auth.backends import ModelBackend
from .models import User


def pending_verification(email, password):
    """Reveal pending signup only after proving knowledge of its password."""
    user = User.objects.filter(email__iexact=email, signup_pending=True,
                               email_verified_at__isnull=True).first()
    if user is None:
        User().set_password(password)  # Match the extra password work for missing/disabled users.
        return False
    return user.check_password(password)


class EmailBackend(ModelBackend):
    """Email-only public authentication; existing IDs/password hashes stay intact."""
    def authenticate(self,request,email=None,password=None,**kwargs):
        if not isinstance(email,str) or password is None:return None
        try:user=User.objects.get(email__iexact=email.strip())
        except (User.DoesNotExist,User.MultipleObjectsReturned):
            User().set_password(password)  # Keep unknown-address password work comparable.
            return None
        if user.check_password(password) and self.user_can_authenticate(user):return user
