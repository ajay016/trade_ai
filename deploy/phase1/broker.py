"""Create local-only RabbitMQ credentials for the optional Celery services."""
import os
from pathlib import Path
import secrets


def main():
    path = Path(__file__).with_name("broker.env")
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        print("Using the existing local broker configuration.")
        return
    password = secrets.token_hex(32)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        output.write("RABBITMQ_DEFAULT_USER=tradehum\nRABBITMQ_DEFAULT_VHOST=tradehum\n")
        output.write(f"RABBITMQ_DEFAULT_PASS={password}\n")
        output.write(f"WEB_CELERY_BROKER_URL=amqp://tradehum:{password}@rabbitmq:5672/tradehum\n")
    print("Created deploy/phase1/broker.env.")


if __name__ == "__main__":
    main()
