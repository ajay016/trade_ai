"""Verify the Linux gateway's TLS identity without issuing a worker command."""
import os
import socket
import ssl
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv("/opt/tradehum/web/.env")
identity = urlsplit(os.environ["WEB_REMOTE_WORKER_ORIGIN"]).hostname
context = ssl.create_default_context(cafile=os.environ["WEB_WORKER_RELEASE_CA"])
with socket.create_connection(("127.0.0.1", 8001), timeout=3) as address:
    with context.wrap_socket(address, server_hostname=identity):
        pass
