import hashlib
import hmac
import json
import uuid
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db import IntegrityError, transaction
from django.views.decorators.debug import sensitive_variables
from billing.models import Subscription
from billing.services import owner_plan_exempt
from .models import TradingAccount


@sensitive_variables("setup_password")
def create_draft_account(owner, data, at=None, *, setup_password=None, placement_approval=None):
    from operations.capacity import notice
    from django.utils import timezone
    from .admission import NeedsReport, screen
    try:
        try:
            return _create_draft_account(owner, data, at, setup_password, placement_approval)
        except NeedsReport as request:
            # The validation transaction has ended. Do not hold the fleet lock
            # while fetching the report. Replay every local check on return.
            proof = screen(*request.identity)
            return _create_draft_account(owner, data, at, setup_password, placement_approval, proof=proof)
    except ValidationError as exc:
        if getattr(exc, 'code', '') == 'windows_capacity_full':
            # Keep the incident after the rejected registration transaction rolls back.
            with transaction.atomic():
                notice(owner.pk, 'account', 1, at or timezone.now())
        raise


@sensitive_variables("setup_password")
@transaction.atomic
def _create_draft_account(owner, data, at, setup_password, placement_approval=None, *, proof=None):
    """Register an identified account and reserve or queue its Windows capacity."""
    expected={"label","broker","server","login","environment","request_id"}
    if not isinstance(data,dict) or set(data)!=expected:
        raise ValidationError("Only account metadata fields are accepted; never send a password")
    for name,length in [("label",100),("broker",80),("server",120),("login",20)]:
        if not isinstance(data[name],str) or not 1<=len(data[name].strip())<=length:
            raise ValidationError("Invalid account metadata")
    if data["environment"] not in ("demo","live") or not data["login"].strip().isascii() or not data["login"].strip().isdigit():
        raise ValidationError("Invalid account environment or account number")
    try:
        request_id=uuid.UUID(str(data["request_id"]))
    except (ValueError,TypeError,AttributeError):
        raise ValidationError("A UUID request_id is required")
    key=settings.ACCOUNT_FINGERPRINT_KEY
    if len(key)<32 or key.startswith("replace-"):
        raise ImproperlyConfigured("Set WEB_ACCOUNT_FINGERPRINT_KEY in web/.env")
    canonical={name:data[name].strip() for name in expected-{"request_id"}}
    canonical["broker"]=canonical["broker"].casefold()
    canonical["server"]=canonical["server"].casefold()
    canonical["login"]=str(int(canonical["login"]))
    digest=hmac.new(key.encode(),json.dumps(canonical,sort_keys=True).encode(),hashlib.sha256).hexdigest()
    # Serialize retries and read the current role even when no subscription exists.
    from operations.capacity import lock_pool
    lock_pool()
    owner=get_user_model().objects.select_for_update().get(pk=owner.pk)
    if not owner.is_active:
        raise ValidationError('The account owner is inactive')
    from .partner_verification import original_payment_due, RECOVER_PROFILE
    if not owner_plan_exempt(owner) and original_payment_due(owner.pk, at):
        raise ValidationError(RECOVER_PROFILE)
    from .catalogue import REGISTRATION_BROKER, server_type_error
    if canonical['broker'] == REGISTRATION_BROKER.casefold():
        mismatch = server_type_error(data['server'], data['environment'])
        if mismatch:
            raise ValidationError(mismatch)
    previous=TradingAccount.objects.filter(owner=owner,creation_request_id=request_id).first()
    if previous:
        if previous.creation_digest != digest:
            raise ValidationError("Request identifier already used with different details", code="registration_request_used")
        return previous,False
    import re
    if canonical['broker'] != REGISTRATION_BROKER.casefold():
        raise ValidationError('Only Exness accounts can be added at this time.')
    if not re.fullmatch(r'exness-[a-z0-9-]+', canonical['server'], re.ASCII):
        raise ValidationError('Enter the exact Exness MT5 server from your broker account.')
    paid_subscription = None
    grouped = False
    included = False
    if not owner_plan_exempt(owner):
        sub=Subscription.objects.select_for_update().filter(owner=owner).first()
        from billing.customer_access import REGISTRATION_ACCESS_STATES, trading_access
        access = trading_access(owner, sub, at)
        state = access.get("state")
        grouped = state in ('paid', 'grace')
        if state == 'paid':
            paid_subscription = sub
        if access.get('reason') == 'overdue_profit':
            from billing.services import OVERDUE_PROFIT_MESSAGE
            raise ValidationError(OVERDUE_PROFIT_MESSAGE)
        from team.allowance import eligible, included_account
        team = eligible(owner, sub, access, lock=True)
        if team:
            if canonical["environment"] != "live":
                raise ValidationError("Team administrators can add real Exness accounts only.")
            included = included_account(owner, access) is None
            if not included and not grouped:
                raise ValidationError("Your included team account is in use. Choose a paid package for additional accounts.")
        elif state not in REGISTRATION_ACCESS_STATES:
            raise ValidationError("An active subscription or trial is required")
        if state != "trial" and canonical["environment"] != "live":
            raise ValidationError("Paid packages accept real Exness MT5 accounts only.")
        registered = TradingAccount.objects.filter(owner=owner, team_included=False).count()
        if not included and registered >= access["slots"]:
            plan = 'One free account' if state == 'complimentary' else ('Free trial' if state == 'trial' else sub.package.name)
            seats = access["slots"]
            raise ValidationError(f"{plan} covers {seats} trading account{'s' if seats != 1 else ''}. "
                                  f"You already have {registered}. Choose a package covering at least "
                                  f"{registered + 1} accounts to add another.")
    # The administered catalogue controls broker names. Legacy server choices
    # must not silently override the server supplied for this account.
    identity=json.dumps([canonical[k] for k in ("broker","server","login")])
    fingerprint=hmac.new(key.encode(),identity.encode(),hashlib.sha256).hexdigest()
    if (TradingAccount.objects.filter(identity_fingerprint=fingerprint).exists() or
            TradingAccount.objects.filter(owner=owner,pending_fingerprint=fingerprint).exists()):
        raise ValidationError("Account identity is already registered")
    from .identity_claims import reserve_key, assign
    from operations.capacity import seat_for_registration
    claim_key=reserve_key(canonical['server'],canonical['login'],now=at)
    candidate = None
    if canonical['environment'] == 'live' and not owner.is_superuser:
        from .admission import NeedsReport, check_owner
        if not proof:
            raise NeedsReport(canonical['broker'], canonical['server'], fingerprint)
        if not hmac.compare_digest(proof[0], fingerprint):
            raise ValidationError('Account details changed. Please submit again.')
        candidate = proof[1]
        check_owner(candidate, owner.pk)
    deferred = False
    try:
        seat = seat_for_registration(owner, at, paid_subscription=paid_subscription, team_slot=included,
                                     request_id=request_id, approval=placement_approval, grouped=grouped)
    except ValidationError as exc:
        if (getattr(exc, 'code', None) != 'windows_capacity_full' or not setup_password
                or not (paid_subscription or included)):
            raise
        deferred = True
        seat = None
    try:
        with transaction.atomic():
            account=TradingAccount.objects.create(owner=owner,team_included=included,label=canonical["label"],broker=data["broker"].strip(),
                server=data["server"].strip(),masked_login="***"+(canonical["login"][-4:] if len(canonical["login"])>4 else ""),environment=canonical["environment"],
                partner_status='pending' if data['environment']=='live' and not owner.is_superuser else '',
                pending_fingerprint=fingerprint,creation_request_id=request_id,creation_digest=digest,identity_claim_key=claim_key)
            assign(claim_key,account,now=at)
            if candidate:
                from django.utils import timezone
                from .models import PartnerAdmission
                PartnerAdmission.objects.create(account=account, client_uid=candidate, checked_at=timezone.now())
            if seat:
                seat.account = account
                seat.save(update_fields=['account'])
    except IntegrityError:
        raise ValidationError("Account identity is already registered; ownership must be reviewed")
    # Registration in either mode does not grant execution; activation and
    # per-send checks remain separate from this identity/capacity transaction.
    from operations.fleet import enqueue
    enqueue(account)
    needs_windows = (settings.LOCAL_COMPOSE_CONTAINER and setup_password and seat
                     and seat.host.name == settings.LOCAL_MT5_NODE and not hasattr(seat.host, 'hostconnection'))
    if deferred or needs_windows:
        from operations.pending_setup import save_details
        from django.utils import timezone
        save_details(account, data['login'], setup_password, at or timezone.now())
    if deferred:
        from operations.capacity import notice
        notice(owner.pk, 'account', 1, at or timezone.now())
    return account,True
