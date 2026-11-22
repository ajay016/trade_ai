import hashlib
import hmac
import json
import uuid
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db import IntegrityError, transaction
from billing.models import Subscription
from billing.services import entitlement, owner_plan_exempt
from .models import TradingAccount


@transaction.atomic
def create_draft_account(owner, data, at=None):
    """Reserve subscription capacity only; no terminal, credentials or orders."""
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
            raise ValidationError("Request identifier already used with different details")
        return previous,False
    import re
    if canonical['broker'] != REGISTRATION_BROKER.casefold():
        raise ValidationError('Only Exness accounts can be added at this time.')
    if not re.fullmatch(r'exness-[a-z0-9-]+', canonical['server'], re.ASCII):
        raise ValidationError('Enter the exact Exness MT5 server from your broker account.')
    if not owner_plan_exempt(owner):
        sub=Subscription.objects.select_for_update().filter(owner=owner).first()
        access = entitlement(sub, at) if sub else {}
        state = access.get("state")
        if state not in ("trial","paid","grace"):
            raise ValidationError("An active subscription or trial is required")
        if state != "trial" and canonical["environment"] != "live":
            raise ValidationError("Paid packages accept real Exness MT5 accounts only.")
        if TradingAccount.objects.filter(owner=owner).count() >= access["slots"]:
            raise ValidationError("All subscribed account slots are already in use. Choose a larger package to add another account.")
    # The administered catalogue controls broker names. Legacy server choices
    # must not silently override the server supplied for this account.
    identity=json.dumps([canonical[k] for k in ("broker","server","login")])
    fingerprint=hmac.new(key.encode(),identity.encode(),hashlib.sha256).hexdigest()
    if (TradingAccount.objects.filter(identity_fingerprint=fingerprint).exists() or
            TradingAccount.objects.filter(owner=owner,pending_fingerprint=fingerprint).exists()):
        raise ValidationError("Account identity is already registered")
    from .identity_claims import reserve_key, assign
    claim_key=reserve_key(canonical['server'],canonical['login'],now=at)
    try:
        with transaction.atomic():
            account=TradingAccount.objects.create(owner=owner,label=canonical["label"],broker=data["broker"].strip(),
                server=data["server"].strip(),masked_login="***"+(canonical["login"][-4:] if len(canonical["login"])>4 else ""),environment=canonical["environment"],
                partner_status='pending' if data['environment']=='live' and not owner.is_superuser else '',
                pending_fingerprint=fingerprint,creation_request_id=request_id,creation_digest=digest,identity_claim_key=claim_key)
            assign(claim_key,account,now=at)
    except IntegrityError:
        raise ValidationError("Account identity is already registered; ownership must be reviewed")
    # Registration in either mode does not grant execution; activation and
    # per-send checks remain separate from this identity/capacity transaction.
    from operations.fleet import enqueue
    enqueue(account)
    return account,True
