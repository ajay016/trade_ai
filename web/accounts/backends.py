from django.contrib.auth.backends import ModelBackend
from .models import User


class EmailBackend(ModelBackend):
    """Email-only public authentication; existing IDs/password hashes stay intact."""
    def authenticate(self,request,email=None,password=None,**kwargs):
        if not isinstance(email,str) or password is None:return None
        try:user=User.objects.get(email__iexact=email.strip())
        except (User.DoesNotExist,User.MultipleObjectsReturned):
            User().set_password(password)  # Keep unknown-address password work comparable.
            return None
        if user.check_password(password) and self.user_can_authenticate(user):return user
