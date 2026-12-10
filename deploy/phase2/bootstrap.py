"""Create isolated loopback TLS and application keys for one-PC worker acceptance."""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import secrets
from cryptography import x509
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--rotate-local-certificate',action='store_true')
    args=parser.parse_args()
    folder=Path(__file__).resolve().parent/'private'
    tls=folder/'tls'
    tls.mkdir(parents=True,exist_ok=True)
    paths=[tls/'server.pem',tls/'server.key',folder/'ca.pem',folder/'worker.env']
    if all(p.exists() for p in paths) and not args.rotate_local_certificate:
        print('Existing Phase 2 configuration retained')
        return
    if any(p.exists() for p in paths) and not all(p.exists() for p in paths):
        raise SystemExit('Incomplete TLS configuration. Recover the private directory before retrying.')
    create_certificates(tls, paths[2], 'localhost', x509.DNSName('localhost'))
    if not paths[3].exists():
        paths[3].write_text('WEB_WORKER_ENCRYPTION_KEY='+Fernet.generate_key().decode()+'\nWEB_ACCOUNT_FINGERPRINT_KEY='+secrets.token_hex(32)+'\n',encoding='ascii')
    print('One-PC TLS configured')


def create_certificates(tls, ca_path, name, subject_alt_name):
    now=datetime.now(timezone.utc)
    issuer=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'TradeHum local worker CA')])
    authority=ec.generate_private_key(ec.SECP256R1())
    def builder(name,key):
        return (x509.CertificateBuilder().subject_name(name).issuer_name(issuer).public_key(key.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=2))
                .not_valid_after(now+timedelta(days=90)))
    identifier=x509.SubjectKeyIdentifier.from_public_key(authority.public_key())
    ca=(builder(issuer,authority).add_extension(x509.BasicConstraints(ca=True,path_length=0),True)
        .add_extension(identifier,False)
        .add_extension(x509.KeyUsage(False,False,False,False,False,True,True,False,False),True)
        .sign(authority,hashes.SHA256()))
    key=ec.generate_private_key(ec.SECP256R1())
    leaf=(builder(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,name)]),key)
          .add_extension(x509.SubjectAlternativeName([subject_alt_name]),False)
          .add_extension(x509.AuthorityKeyIdentifier.from_issuer_subject_key_identifier(identifier),False)
          .add_extension(x509.BasicConstraints(ca=False,path_length=None),True)
          .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),False)
          .sign(authority,hashes.SHA256()))
    (tls/'server.pem').write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
    (tls/'server.key').write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    ca_path.write_bytes(ca.public_bytes(serialization.Encoding.PEM))

if __name__=='__main__':
    main()
