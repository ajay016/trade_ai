"""Check transport authentication without sending a message or exposing secrets."""
from django.conf import settings
from django.core.mail import get_connection
import smtplib


def check():
    if settings.EMAIL_BACKEND!='django.core.mail.backends.smtp.EmailBackend':
        return {'status':'SMTP_BACKEND_REQUIRED','emails_sent':0}
    if not all((settings.IDENTITY_EMAIL_ENABLED,settings.EMAIL_HOST,settings.EMAIL_HOST_USER,
                settings.EMAIL_HOST_PASSWORD,settings.DEFAULT_FROM_EMAIL)):
        return {'status':'EMAIL_CONFIGURATION_INCOMPLETE','emails_sent':0}
    if settings.EMAIL_HOST.casefold()=='smtp.gmail.com' and len(settings.EMAIL_HOST_PASSWORD.replace(' ',''))!=16:
        return {'status':'GMAIL_APP_PASSWORD_REQUIRED','emails_sent':0}
    connection=None
    try:
        connection=get_connection(timeout=20)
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
