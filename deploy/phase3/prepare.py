"""Build an address-bound certificate and a portable PC2 kit from reviewed files."""
import argparse
from datetime import datetime, timezone
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
import sys

from cryptography import x509

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent / 'phase2'), str(ROOT / 'web')]
from bootstrap import create_certificates
sys.path.insert(0, str(HERE.parent/'windows'))
from publish import publish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--address', type=IPv4Address, required=True)
    parser.add_argument('--terminal', type=Path, required=True)
    args = parser.parse_args()
    if not any(args.address in IPv4Network(cidr) for cidr in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        parser.error('Choose the main PC private LAN address.')
    servers = args.terminal.parent / 'config' / 'servers.dat'
    if not servers.is_file():
        parser.error('The broker template needs config/servers.dat.')
    private = HERE / 'private'
    tls = private / 'tls'
    tls.mkdir(parents=True, exist_ok=True)
    ca = private / 'gateway-ca.pem'
    leaf = tls / 'server.pem'
    materials = [ca, leaf, tls / 'server.key']
    if not any(p.exists() for p in materials):
        create_certificates(tls, ca, str(args.address), x509.IPAddress(args.address))
    if not all(p.is_file() for p in materials):
        parser.error('Incomplete LAN TLS configuration.')
    cert = x509.load_pem_x509_certificate(leaf.read_bytes())
    names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    if args.address not in names.get_values_for_type(x509.IPAddress) or cert.not_valid_after_utc <= datetime.now(timezone.utc):
        parser.error('Existing LAN certificate needs replacement before redistributing the kit.')
    (private/'lan.env').write_text(f'TRADEHUM_LAN_IP={args.address}\n', encoding='ascii')
    print('Published Windows worker release', publish(args.terminal, private/'wheels', private/'releases'))


if __name__ == '__main__':
    main()
