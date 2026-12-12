"""Check transport authentication without sending a message or exposing secrets."""
from django.conf import settings
from django.core.mail import mailers
import smtplib


def check():
    config = settings.MAILERS["default"]
    if config.get("BACKEND") != "django.core.mail.backends.smtp.EmailBackend":
        return {'status':'SMTP_BACKEND_REQUIRED','emails_sent':0}
    smtp = config.get("OPTIONS", {})
    if not all((settings.IDENTITY_EMAIL_ENABLED, smtp.get("host"), smtp.get("username"),
                smtp.get("password"), settings.DEFAULT_FROM_EMAIL)):
        return {'status':'EMAIL_CONFIGURATION_INCOMPLETE','emails_sent':0}
    if smtp["host"].casefold() == "smtp.gmail.com" and len(smtp["password"].replace(" ", "")) != 16:
        return {'status':'GMAIL_APP_PASSWORD_REQUIRED','emails_sent':0}
    connection=None
    try:
        connection = mailers["default"]
        connection.timeout = 20
        connection.open()
        return {'status':'SMTP_AUTHENTICATION_PASSED','emails_sent':0}
    except smtplib.SMTPAuthenticationError:
        return {'status':'SMTP_AUTHENTICATION_REJECTED','emails_sent':0}
    except (smtplib.SMTPException,OSError):
        return {'status':'SMTP_CONNECTION_FAILED','emails_sent':0}
    finally:
        if connection:
            try:connection.close()
            except (smtplib.SMTPException,OSError):pass
