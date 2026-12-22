"""Positive list of delegated data and actions. New pages are private by default."""
from dataclasses import dataclass

from django.core.exceptions import ValidationError


@dataclass(frozen=True)
class Feature:
    group: str
    label: str
    description: str
    model: str
    columns: str
    search: str
    actions: tuple = ()
    sensitive: bool = False
    singleton: bool = False

    @property
    def fields(self):
        return self.columns.split()


CUSTOMERS = "Customer management"
HOSTS = "Windows hosting"
TRADING = "Trading operations"
BILLING = "Plans & billing"
SITE = "Workspace & delivery"
PEOPLE = "email first_name last_name"
SERVER = "name display_name"
ACCOUNT = "account__label"
FEATURES = {
    "marketing": Feature(CUSTOMERS, "Marketing Analytics", "View aggregate conversions and revenue. Write access also allows recording ad spend.",
        "marketing.Campaign", "source medium name", "name", ("spend",)),
    "customers": Feature(CUSTOMERS, "Customers", "Review registered customers and edit their display names.",
        "accounts.User", "email first_name last_name is_active date_joined", PEOPLE, ("edit-name",)),
    "access": Feature(CUSTOMERS, "Customer access", "Grant or remove a free account or sandbox tester access.",
        "accounts.User", "email first_name last_name free_access sandbox_access", PEOPLE, ("free", "sandbox"), True),
    "trials": Feature(CUSTOMERS, "Free trials", "Approve or decline pending trial requests.",
        "operations.TrialRequest", "owner__email package__name slots state submitted_at decided_at", "owner__email",
        ("approve", "decline")),
    "enquiries": Feature(CUSTOMERS, "Sales enquiries", "Read enquiries and mark them reviewed.",
        "billing.SalesEnquiry", "customer__email accounts message created_at reviewed_at", "customer__email message", ("review",)),
    "delete-customers": Feature(CUSTOMERS, "Delete customers", "Permanently remove unused customer logins without linked records.",
        "accounts.User", "email first_name last_name date_joined", PEOPLE, ("delete-user",), True),
    "limits": Feature(HOSTS, "Windows terminal limits", "Edit server names and slot limits. Increasing capacity can assign waiting accounts.",
        "operations.WorkerHost", "name display_name in_use capacity reserved cleaning concurrency heartbeat_at", SERVER, ("rename", "resize"), True),
    "servers": Feature(HOSTS, "Server assignments", "Pause or resume new assignments on a registered server.",
        "operations.WorkerHost", "name display_name enabled draining heartbeat_at", SERVER, ("drain", "resume"), True),
    "waiting": Feature(HOSTS, "Capacity alerts & reservations", "See requests for hosting capacity.",
        "operations.CapacityNotice", "owner__email stage required created_at resolved_at", "owner__email"),
    "setup": Feature(HOSTS, "Account setup requests", "Track setup progress and expiry.",
        "operations.PendingAccountSetup", "account__label state submitted_at expires_at", ACCOUNT),
    "slots": Feature(HOSTS, "Windows terminal slots", "Inspect terminal inventory without installation paths.",
        "operations.TerminalSlot", "host__name name broker server enabled", "name host__name broker server"),
    "releases": Feature(HOSTS, "Worker releases", "Check installation results and last reports.",
        "operations.WorkerReleaseReport", "host__name outcome reported_at", "host__name"),
    "provisioning": Feature(HOSTS, "Terminal provisioning", "Review provisioning attempts.",
        "operations.TerminalPreparation", "account__label code attempts updated_at", ACCOUNT),
    "resources": Feature(HOSTS, "Terminal resources", "Review resource observation windows.",
        "operations.ResourceObservation", "machine state started_at ends_at", "machine"),
    "accounts": Feature(TRADING, "Trading accounts", "Review connection status and masked logins.",
        "trading.TradingAccount", "label owner__email broker server masked_login environment status", "label owner__email broker"),
    "remove-accounts": Feature(TRADING, "Delete trading accounts", "Request permanent removal of customer trading accounts and terminals.",
        "trading.TradingAccount", "label owner__email broker masked_login environment status", "label owner__email",
        ("delete-account",), True),
    "deals": Feature(TRADING, "Trades & reports", "View broker deal history and results.",
        "reporting.Deal", "account__label occurred_at symbol side volume profit commission currency", "account__label symbol"),
    "operations": Feature(TRADING, "Operations", "Review worker states and recent results.",
        "operations.AccountWorker", "account__label enabled state code last_success_at failures", ACCOUNT),
    "incidents": Feature(TRADING, "Activity & incidents", "Review operational events.",
        "operations.WorkerEvent", "worker__account__label code recorded_at", "worker__account__label code"),
    "processes": Feature(TRADING, "Trading processes", "Check process status and last observations.",
        "operations.AccountProcess", "account__label host__name state code observed_at", ACCOUNT),
    "reports": Feature(TRADING, "Account report collection", "Track reporting coverage and retries.",
        "reporting.CollectionProgress", "account__label status controller_status attempted_at succeeded_at", ACCOUNT),
    "brokers": Feature(TRADING, "Broker catalogue", "Enable or disable existing brokers for registration.",
        "trading.Broker", "name active updated_at", "name", ("broker",)),
    "entries": Feature(TRADING, "Trade controls", "Stop or resume new entries across all accounts, including real accounts.",
        "operations.PlatformControl", "entries_blocked stop_epoch", "", ("entries",), True, True),
    "close": Feature(TRADING, "Close trades", "Request closure of positions across all accounts, including real accounts.",
        "operations.PlatformControl", "entries_blocked", "", ("close",), True, True),
    "plans": Feature(BILLING, "Packages", "Edit monthly plan terms and activate or deactivate packages.",
        "billing.PackageVersion", "name billing_type price currency version active", "name", ("terms", "availability"), True),
    "subscriptions": Feature(BILLING, "Subscriptions", "Review package and subscription dates.",
        "billing.Subscription", "owner__email package__name slots paid_through trial_end cancelled_at", "owner__email package__name"),
    "invoices": Feature(BILLING, "Invoices", "Review invoice amounts and payment dates.",
        "billing.Invoice", "subscription__owner__email amount currency issued_at paid_at", "subscription__owner__email"),
    "refunds": Feature(BILLING, "Record refunds", "Record a completed refund against a paid invoice. No money is sent.",
        "billing.Invoice", "subscription__owner__email amount currency paid_at", "subscription__owner__email", ("refund",), True),
    "monthly": Feature(BILLING, "Monthly plan settings", "Change grace and extension periods.",
        "billing.BillingPolicy", "automatic_grace_days max_extension_days", "", ("monthly",), False, True),
    "trial-settings": Feature(BILLING, "Free trial settings", "Edit trial availability, duration and account limits.",
        "billing.BillingPolicy", "trial_enabled trial_days trial_account_limit", "", ("trial-settings",), False, True),
    "notifications": Feature(SITE, "Notification settings", "View delivery status. Write access includes viewing and editing private recipients.",
        "operations.CapacitySettings", "email_enabled telegram_enabled", "", ("notifications",), True, True),
    "pages": Feature(SITE, "Website pages", "Review and publish public policy text.",
        "billing.WebsitePolicy", "slug revision updated_at body", "slug", ("publish",), True),
    "help": Feature(SITE, "Help & readiness", "Edit the public support channel and video links.",
        "billing.HelpPublication", "telegram revision", "", ("help",), False, True),
}


def validate_grants(values):
    if not isinstance(values, dict) or set(values).difference(FEATURES):
        raise ValidationError("Unknown permission. Reload the permission editor.")
    for key, level in values.items():
        if level not in ("none", "read", "write") or (level == "write" and not FEATURES[key].actions):
            raise ValidationError(f"Invalid access level for {FEATURES[key].label}.")
    return {k: v for k, v in values.items() if v != "none"}
