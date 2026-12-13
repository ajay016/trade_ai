from datetime import datetime, timedelta, timezone
from functools import partial
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
from django.conf import settings
from django.core.files import locks
from django.core.management.base import BaseCommand, CommandError

from operations.gateway_tls import _replace, renewing_server
from operations.remote_agent import trusted_origin
from worker_gateway.security import cipher


def certificate(folder, *, address, initialize=False):
    """Use a stable private LAN root so PC2 continues to trust renewed leaves."""
    folder.mkdir(parents=True, exist_ok=True)
    pem = serialization.Encoding.PEM
    password = settings.WORKER_ENCRYPTION_KEY.encode()
    key_format = serialization.PrivateFormat.PKCS8
    now = datetime.now(timezone.utc)
    ca_file, key_file = folder/'ca.pem', folder/'ca-key.pem'
    leaf_file, leaf_key = folder/'server.pem', folder/'server-key.pem'
    with (folder/'issuance.lock').open('a+b') as lock:
        locks.lock(lock, locks.LOCK_EX)
        if initialize and not any(p.exists() for p in (ca_file,key_file,leaf_file,leaf_key)):
            key = ec.generate_private_key(ec.SECP256R1())
            name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'TradeHum main LAN worker CA')])
            ca = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                  .public_key(key.public_key()).serial_number(x509.random_serial_number())
                  .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=3650))
                  .add_extension(x509.BasicConstraints(ca=True,path_length=0),True)
                  .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()),False)
                  .add_extension(x509.KeyUsage(False,False,False,False,False,True,True,False,False),True)
                  .sign(key,hashes.SHA256()))
            _replace(key_file,key.private_bytes(pem,key_format,serialization.BestAvailableEncryption(password)))
            _replace(ca_file,ca.public_bytes(pem))
        ca = x509.load_pem_x509_certificate(ca_file.read_bytes())
        if ca.not_valid_after_utc <= now+timedelta(days=7):
            raise CommandError('Rotate the LAN trust anchor before issuing another server certificate.')
        if leaf_file.exists():
            leaf = x509.load_pem_x509_certificate(leaf_file.read_bytes())
            leaf.verify_directly_issued_by(ca)
            names = leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
            if address not in names.get_values_for_type(x509.IPAddress):
                raise CommandError('The configured IP differs from the gateway certificate.')
            if leaf.not_valid_after_utc > now+timedelta(days=7) and any(
                    isinstance(e.value,x509.AuthorityKeyIdentifier) for e in leaf.extensions):
                return leaf.serial_number
        issuer = serialization.load_pem_private_key(key_file.read_bytes(),password)
        if issuer.public_key().public_numbers() != ca.public_key().public_numbers():
            raise CommandError('The issuer key does not match the public LAN certificate.')
        if not leaf_key.exists():
            key = ec.generate_private_key(ec.SECP256R1())
            _replace(leaf_key,key.private_bytes(pem,key_format,serialization.BestAvailableEncryption(password)))
        key = serialization.load_pem_private_key(leaf_key.read_bytes(),password)
        leaf = (x509.CertificateBuilder()
                .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,str(address))]))
                .issuer_name(ca.subject).public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now-timedelta(minutes=5)).not_valid_after(min(now+timedelta(days=90),ca.not_valid_after_utc))
                .add_extension(x509.BasicConstraints(ca=False,path_length=None),True)
                .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()),False)
                .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(issuer.public_key()),False)
                .add_extension(x509.SubjectAlternativeName([x509.IPAddress(address)]),False)
                .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),False)
                .sign(issuer,hashes.SHA256()))
        _replace(leaf_file,leaf.public_bytes(pem))
        return leaf.serial_number


class Command(BaseCommand):
    help = 'Serve the main project worker API over private LAN HTTPS using the existing Django database.'

    def add_arguments(self, parser):
        parser.add_argument('--prepare',action='store_true',help='Initialize or verify LAN TLS and exit.')

    def handle(self, *args, **options):
        url = trusted_origin(settings.REMOTE_WORKER_ORIGIN)
        address = IPv4Address(url.hostname)
        if not any(address in IPv4Network(cidr) for cidr in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
            raise CommandError('This LAN listener requires a private IPv4 address.')
        folder = Path(settings.WORKER_RELEASE_CA).parent
        if (Path(settings.WORKER_RELEASE_CA) != folder/'ca.pem' or not folder.is_absolute()
                or not settings.WORKER_GATEWAY_ENABLED or str(address) not in settings.WORKER_ALLOWED_HOSTS):
            raise CommandError('Check the worker public CA path, allowed hosts and gateway setting.')
        cipher()
        if options['prepare']:
            certificate(folder,address=address,initialize=True)
            self.stdout.write(f'LAN TLS ready for {url.geturl()}')
            return
        from worker_gateway.api import app, configure_private_server
        configure_private_server()
        # The certificate always identifies the advertised LAN IP. In Docker
        # only the published host endpoint is reachable by Windows agents.
        bind = ('0.0.0.0', 8001) if settings.LOCAL_COMPOSE_CONTAINER else (str(address), url.port or 443)
        renewing_server(app,folder,port=bind[1],host=bind[0],
                        renew=partial(certificate,address=address)).run()
