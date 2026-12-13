"""Private local gateway TLS; never installs a global CA or enables execution."""
import asyncio
from datetime import datetime,timezone,timedelta
from pathlib import Path
import ipaddress
import logging
import os
import ssl
from tempfile import NamedTemporaryFile
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID,ExtendedKeyUsageOID
from django.conf import settings
from django.core.files import locks
from django.core.exceptions import ValidationError
from worker_gateway.security import cipher


def directory():
    return settings.BASE_DIR.parent/'data/product_platform/gateway_tls'


RENEW_BEFORE = timedelta(days=7)


def _issue(public_key, now):
    # The CA signs one localhost certificate. Its private key never goes to disk.
    ca_key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
    ca_name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'SignalDesk local gateway CA')])
    ca=(x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name)
        .public_key(ca_key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=90))
        .add_extension(x509.BasicConstraints(ca=True,path_length=0),critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),critical=False)
        .add_extension(x509.KeyUsage(False,False,False,False,False,True,True,False,False),critical=True)
        .sign(ca_key,hashes.SHA256()))
    certificate=(x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')]))
        .issuer_name(ca_name).public_key(public_key).serial_number(x509.random_serial_number())
        .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=False,path_length=None),critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(public_key),critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),critical=False)
        .add_extension(x509.KeyUsage(True,False,True,False,False,False,False,False,False),critical=True)
        .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'),
            x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),critical=False)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),critical=False)
        .sign(ca_key,hashes.SHA256()))
    return ca, certificate


def initialize(folder=None):
    if folder is None and settings.LOCAL_COMPOSE_CONTAINER:
        raise ValidationError('The Linux gateway manages its HTTPS certificate automatically.')
    folder=Path(folder or directory())
    if folder.exists():raise ValidationError('GATEWAY_TLS_DIRECTORY_EXISTS')
    cipher()
    key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
    ca, certificate = _issue(key.public_key(), datetime.now(timezone.utc))
    folder.mkdir(parents=True,exist_ok=False)
    (folder/'ca.pem').write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    (folder/'server.pem').write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    # The signing CA private key is discarded. The leaf key is encrypted at rest.
    (folder/'server-key.pem').write_bytes(key.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(settings.WORKER_ENCRYPTION_KEY.encode())))
    return status(folder)


def _issuer(cert, folder):
    for authority in x509.load_pem_x509_certificates((folder/'ca.pem').read_bytes()):
        try:
            cert.verify_directly_issued_by(authority)
        except (ValueError, InvalidSignature):
            continue
        return authority
    raise ValidationError('The local gateway certificate does not match its trust file.')


def _material(folder):
    cert = x509.load_pem_x509_certificate((folder/'server.pem').read_bytes())
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(str(folder/'server.pem'), str(folder/'server-key.pem'), settings.WORKER_ENCRYPTION_KEY)
    return cert, _issuer(cert, folder)


def compose_status():
    """Inspect the certificate actually served, without giving the website its signing key."""
    import socket
    from urllib.parse import urlsplit
    try:
        origin = settings.REMOTE_WORKER_ORIGIN
        context = ssl.create_default_context(cafile=settings.WORKER_RELEASE_CA)
        with socket.create_connection(('gateway', 8001), timeout=3) as sock:
            with context.wrap_socket(sock, server_hostname=urlsplit(origin).hostname) as secure:
                cert = x509.load_der_x509_certificate(secure.getpeercert(binary_form=True))
        return dict(origin=origin, expires_at=cert.not_valid_after_utc.isoformat(), expired=False)
    except (OSError, ValueError) as exc:
        raise ValidationError('Could not verify the Linux gateway certificate.') from exc


def status(folder=None, *, allow_expired=False):
    folder=Path(folder or directory())
    try:
        cert, authority = _material(folder)
        expires = min(cert.not_valid_after_utc, authority.not_valid_after_utc)
        expired = expires <= datetime.now(timezone.utc)
        if expired and not allow_expired:raise ValueError
    except (OSError,ValueError):raise ValidationError('GATEWAY_TLS_UNAVAILABLE') from None
    return dict(status='GATEWAY_TLS_CONFIGURED',origin='https://localhost:8443',
        ca_file=str(folder/'ca.pem'),expires_at=expires.isoformat(),expired=expired,
        trading_started=False,orders_sent=0)


def _replace(path, content):
    handle = NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def ensure_current(folder, *, now=None):
    """Renew a validly configured installation, including an expired legacy one."""
    now = now or datetime.now(timezone.utc)
    try:
        with (folder/'renewal.lock').open('a+b') as lock:
            if not locks.lock(lock, locks.LOCK_EX):
                raise ValidationError('Could not acquire the local certificate renewal lock.')
            cert, issuer = _material(folder)
            if min(cert.not_valid_after_utc, issuer.not_valid_after_utc) > now + RENEW_BEFORE:
                return cert.serial_number
            ca, replacement = _issue(cert.public_key(), now)
            pem = serialization.Encoding.PEM
            # Publish both anchors first. A crash between replacements leaves
            # the old certificate verifiable and a retry can finish normally.
            _replace(folder/'ca.pem', ca.public_bytes(pem) + issuer.public_bytes(pem))
            _replace(folder/'server.pem', replacement.public_bytes(pem))
            return replacement.serial_number
    except (ValueError, OSError) as exc:
        raise ValidationError('Could not renew the local gateway certificate. Check the TLS files and worker key.') from exc


class ServingCertificate:
    """Swap the context for new TLS handshakes without disturbing open connections."""
    def __init__(self, folder, renew=ensure_current):
        self.folder = folder
        self.renew = renew
        self.serial = renew(folder)

    def configure(self, config, default_factory):
        self.load_context = default_factory
        listener = default_factory()
        self.current = listener
        def select_context(connection, name, initial):
            connection.context = self.current
        listener.sni_callback = select_context
        return listener

    async def refresh(self):
        try:
            serial = await asyncio.to_thread(self.renew, self.folder)
            if serial != self.serial:
                self.current = self.load_context()
                self.serial = serial
        except (ValidationError, OSError, ValueError):
            logging.getLogger(__name__).exception('Local gateway certificate renewal will retry on the next check.')


def renewing_server(app, folder, *, port=8443, host='127.0.0.1', renew=ensure_current):
    import uvicorn
    serving = ServingCertificate(folder, renew)
    config = uvicorn.Config(app, host=host, port=port,
                            ssl_certfile=str(folder/'server.pem'), ssl_keyfile=str(folder/'server-key.pem'),
                            ssl_keyfile_password=settings.WORKER_ENCRYPTION_KEY,
                            ssl_context_factory=serving.configure, callback_notify=serving.refresh,
                            timeout_notify=3600, proxy_headers=False, access_log=False)
    return uvicorn.Server(config)


def serve():
    from worker_gateway.api import app, configure_private_server
    configure_private_server()
    renewing_server(app, directory()).run()
