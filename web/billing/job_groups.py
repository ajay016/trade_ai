# Explicit lock numbers are stable across releases and independent of hash seeds.
GROUPS = {
    "renewals": (1, "finance"),
    "statements": (2, "reporting"),
    "changes": (3, "finance"),
    "billing_mail": (4, "communications"),
    "capacity": (5, "capacity"),
    "capacity_mail": (6, "communications"),
    "partners": (7, "reporting"),
}

LABELS = {
    "renewals": "Renewal invoices", "statements": "Profit-share statements",
    "changes": "Scheduled package changes", "billing_mail": "Invoice emails",
    "capacity": "Trial expiry, slot allocation and account setup",
    "capacity_mail": "Trial, capacity and setup notifications", "partners": "Broker partner checks",
}
