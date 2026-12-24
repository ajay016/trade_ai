from django.contrib.auth.backends import ModelBackend
from .models import User, AuthenticationAudit, RootAuthenticator


class EmailBackend(ModelBackend):
    def get_user(self, user_id):
        # Include the two navigation flags in the normal session lookup. Do
        # not fetch grants or private invitation data on customer requests.
        from django.db.models import Exists, OuterRef
        from team.models import Membership
        user = User.objects.annotate(
            _has_authenticator=Exists(RootAuthenticator.objects.filter(user_id=OuterRef("pk"))),
            _used_email_codes=Exists(AuthenticationAudit.objects.filter(
                user_id=OuterRef("pk"), action="email_login_verified")),
            _team_login=Exists(Membership.objects.filter(user_id=OuterRef("pk"))),
            _earlier_owner=Exists(User.objects.filter(is_superuser=True, pk__lt=OuterRef("pk"))),
        ).filter(pk=user_id).first()
        return user if user and self.user_can_authenticate(user) else None

    """Email-only public authentication; existing IDs/password hashes stay intact."""
    def authenticate(self,request,email=None,password=None,**kwargs):
        if request is not None:
            request._pending_verification = False
        if not isinstance(email,str) or password is None:return None
        try:user=User.objects.get(email__iexact=email.strip())
        except (User.DoesNotExist,User.MultipleObjectsReturned):
            User().set_password(password)  # Keep unknown-address password work comparable.
            return None
        if user.check_password(password):
            if self.user_can_authenticate(user):
                return user
            # Reuse this password proof for the pending-account hint. Unknown,
            # inactive and incorrect credentials still cost one password hash.
            if request is not None and user.signup_pending and not user.email_verified_at:
                request._pending_verification = True
