"""Role-specific destinations shared by the sidebar, mobile menu and page finder."""
from django.urls import reverse


PRIMARY = (
    ('overview', 'Overview', '/overview/'),
    ('accounts', 'Accounts', '/accounts/'),
    ('trades', 'Trades & reports', '/trades/'),
)

OWNER_GROUPS = (
    ('Windows hosting', (
        ('controllers', 'Servers & waiting customers', 'hosting-overview'),
        ('controllers', 'Account setup requests', 'host-setup-requests'),
        ('controllers', 'Windows terminal limits', 'host-setup'),
        ('controllers', 'Windows terminal slots', 'host-terminals'),
        ('controllers', 'Register a Windows machine', 'host-register'),
        ('controllers', 'Worker pairing', 'host-pairing'),
        ('controllers', 'Gateway certificate', 'host-gateway'),
        ('controllers', 'Trading service recovery', 'host-recovery'),
        ('notifications', 'Capacity alerts & reservations', 'capacity-alerts'),
        ('accounts', 'Terminal provisioning', 'terminal-provisioning'),
        ('incidents', 'Terminal resources', 'terminal-resources'),
    )),
    ('Customer management', (
        ('users', 'Customers', '/users/'),
        ('customer-access', 'Customer access', 'manage-customer-access'),
        ('users', 'Free trials', 'trial-queue'),
        ('users', 'Sales enquiries', 'sales-enquiries'),
    )),
    ('Plans & billing', (
        ('packages', 'Plans & payments', '/packages/'),
        ('subscription', 'Billing processing', '/billing/processing/'),
        ('offers', 'Monthly plan settings', 'monthly-settings'),
        ('packages', 'Profit-sharing settings', 'profit-settings'),
        ('offers', 'Free trial settings', 'trial-settings'),
    )),
    ('Trading operations', (
        ('controllers', 'Operations', '/controllers/'),
        ('incidents', 'Activity & incidents', '/incidents/'),
        ('accounts', 'Account setup centre', 'setup-status'),
        ('accounts', 'Broker catalogue', 'broker-catalogue'),
        ('trades', 'Account report collection', 'fleet-report-collection'),
        ('controllers', 'Trade controls', 'owner-close-all'),
    )),
    ('Connections & delivery', (
        ('notifications', 'Notification settings', 'notification-settings'),
        ('notifications', 'Telegram connection', 'telegram-connection'),
        ('incidents', 'Message delivery rehearsal', 'signal-inbox'),
        ('profile', 'Email connection check', 'email-check'),
    )),
    ('Workspace settings', (
        ('policies', 'Website pages', 'manage-policies'),
        ('profile', 'Sign-in security', 'profile-security'),
    )),
    ('', (
        ('help', 'Help & readiness', '/help/'),
    )),
)

CUSTOMER_LINKS = (
    ('offers', 'Packages', 'customer-offers'),
    ('subscription', 'Subscription', '/billing/'),
    ('notifications', 'Activity', '/notifications/'),
    ('profile', 'Profile', '/profile/'),
    ('help', 'Help & readiness', '/help/'),
)


def destinations(owner, path):
    groups = (('', PRIMARY), *OWNER_GROUPS) if owner else (('', PRIMARY + CUSTOMER_LINKS),)
    items = []
    current = None
    best_length = 0
    for group, links in groups:
        for icon, label, target in links:
            base = target if target.startswith('/') else reverse(target)
            url = base + '#section-machines' if target == 'host-setup' else base
            item = dict(key=icon, label=label, url=url, group=group, active=False)
            items.append(item)
            if path.startswith(base) and len(base) > best_length:
                current, best_length = item, len(base)
    if current:
        current['active'] = True
    return items


def panel_navigation(request):
    if not request.user.is_authenticated:
        return {}
    owner = request.user.is_superuser
    section = request.path.strip('/').split('/')[0]
    if request.path == reverse('manage-customer-access'):
        section = 'customer-access'
    if request.path.startswith(reverse('manage-policies')):
        section = 'policies'
    from billing.presentation import billing_summary
    from operations.models import CapacityNotice, PlatformControl
    pending = CapacityNotice.objects.filter(resolved_at=None)
    items = destinations(owner, request.path)
    if owner:
        from billing.trials import pending as pending_trials
        for item in items:
            if item['url'] == reverse('trial-queue'):
                item['trial_count'] = pending_trials().count()
    active_group = next((item['group'] for item in items if item['active']), '')
    entry_pause = (section in ('accounts','overview','controllers','trades') and request.path != reverse('owner-close-all')
                   and PlatformControl.objects.filter(pk=1,entries_blocked=True).exists())
    return dict(panel_nav=items, panel_active_group=active_group, panel_owner=owner, panel_section=section, panel_entry_pause=entry_pause,
                panel_billing=billing_summary(request.user, viewer=request.user), hosting_alert=owner and pending.exists())
