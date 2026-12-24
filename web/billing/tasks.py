from config.celery_app import app
from .background import execute
from .job_groups import GROUPS


@app.task(name="tradehum.identity_mail")
def identity_mail():
    from accounts.identity_delivery import poll
    try:
        poll()
    except Exception as exc:
        raise RuntimeError(f"Identity delivery deferred ({type(exc).__name__})") from None


@app.task(name="tradehum.maintenance")
def maintenance(name):
    if name not in GROUPS:
        raise ValueError("Unknown maintenance job")
    try:
        execute(name, "celery")
    except Exception as exc:
        # Provider responses or database diagnostics can contain personal data.
        raise RuntimeError(f"{name} deferred ({type(exc).__name__})") from None
