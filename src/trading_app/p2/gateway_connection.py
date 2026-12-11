"""TLS connection setup shared by Windows gateway clients."""
import http.client
from pathlib import Path
import ssl


def connect_gateway(url, ca_file, *, timeout=2):
    """Authenticate TCP/TLS before submitting any signed HTTP request."""
    previous = None
    rejection = None
    for attempt in range(2):
        try:
            pem = Path(ca_file).read_text(encoding='ascii') if ca_file else None
            if pem is not None and not pem.strip():
                raise ValueError('Empty trust bundle')
            context = ssl.create_default_context(cadata=pem)
        except (OSError, ValueError) as exc:
            raise ValueError('PRODUCT_TLS_CA_UNAVAILABLE') from exc
        if rejection is not None and pem == previous:
            raise rejection
        conn = http.client.HTTPSConnection(url.hostname, url.port or 443, timeout=timeout, context=context)
        if url.hostname == 'localhost':
            dial = conn._create_connection
            conn._create_connection = lambda address, *a, **kw: dial(('127.0.0.1', address[1]), *a, **kw)
        try:
            conn.connect()
            return conn
        except ssl.SSLCertVerificationError as exc:
            conn.close()
            if attempt or not ca_file or url.hostname not in ('localhost', '127.0.0.1'):
                raise
            # Only re-handshake when the private trust file rotated in flight.
            previous, rejection = pem, exc
        except BaseException:
            conn.close()
            raise
