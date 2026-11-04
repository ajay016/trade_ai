"""Private local gateway TLS; never installs a global CA or enables execution."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import ipaddress
import ssl
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID,ExtendedKeyUsageOID
from django.conf import settings
from django.core.exceptions import ValidationError
from worker_gateway.security import cipher


def directory():
    return settings.BASE_DIR.parent/'data/product_platform/gateway_tls'


def initialize(folder=None):
    folder=Path(folder or directory())
    # Never replace trust material while existing workers may use it.
    if folder.exists():raise ValidationError('GATEWAY_TLS_DIRECTORY_EXISTS')
    cipher()  # Validate the configured encryption key before writing anything.
    now=datetime.now(timezone.utc)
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
    key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
    certificate=(x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')]))
        .issuer_name(ca_name).public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=False,path_length=None),critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()),critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),critical=False)
        .add_extension(x509.KeyUsage(True,False,True,False,False,False,False,False,False),critical=True)
        .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'),
            x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),critical=False)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),critical=False)
        .sign(ca_key,hashes.SHA256()))
    folder.mkdir(parents=True,exist_ok=False)
    (folder/'ca.pem').write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    (folder/'server.pem').write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    # The signing CA private key is discarded. The leaf key is encrypted at rest.
    (folder/'server-key.pem').write_bytes(key.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(settings.WORKER_ENCRYPTION_KEY.encode())))
    return status(folder)


def status(folder=None):
    folder=Path(folder or directory())
    try:
        cert=x509.load_pem_x509_certificate((folder/'server.pem').read_bytes())
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(str(folder/'server.pem'),str(folder/'server-key.pem'),settings.WORKER_ENCRYPTION_KEY)
        ssl.create_default_context(cafile=str(folder/'ca.pem'))
        expires=cert.not_valid_after_utc
        if expires<=datetime.now(timezone.utc):raise ValueError
    except (OSError,ValueError):raise ValidationError('GATEWAY_TLS_UNAVAILABLE') from None
    return dict(status='GATEWAY_TLS_CONFIGURED',origin='https://localhost:8443',
        ca_file=str(folder/'ca.pem'),expires_at=expires.isoformat(),
        trading_started=False,orders_sent=0)


def serve():
    import uvicorn
    folder=directory();status(folder)
    # No public binding, proxy trust, auto reload, execution flag or policy change.
    uvicorn.run('worker_gateway.api:app',host='127.0.0.1',port=8443,
        ssl_certfile=str(folder/'server.pem'),ssl_keyfile=str(folder/'server-key.pem'),
        ssl_keyfile_password=settings.WORKER_ENCRYPTION_KEY,proxy_headers=False,
        access_log=False)
