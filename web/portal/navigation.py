"""Role-specific destinations shared by the sidebar, mobile menu and page finder."""
from django.db.models import Count, Q
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


PRIMARY = (
    ('overview', 'Overview', '/overview/'),
    ('accounts', 'Accounts', '/accounts/'),
    ('trades', 'Trades & reports', '/trades/'),
)

OWNER_GROUPS = (
    ('Windows hosting', (
        ('controllers', 'Servers & waiting customers', 'hosting-overview'),
        ('controllers', 'Server access', 'server-access'),
        ('controllers', 'Connection guide', 'hosting-guide'),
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
        ('notifications', 'Customer emails', 'customer-emails'),
        ('users', 'Sales enquiries', 'sales-enquiries'),
        ('trades', 'Marketing Analytics', 'marketing:overview'),
    )),
    ('Plans & billing', (
        ('packages', 'Plans & payments', '/packages/'),
        ('packages', 'NOWPayments settings', 'nowpayments-settings'),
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
        ('notifications', 'Telegram channel', 'telegram-channel'),
        ('notifications', 'Telegram connection', 'telegram-connection'),
        ('incidents', 'Message delivery rehearsal', 'signal-inbox'),
        ('profile', 'Email connection check', 'email-check'),
    )),
    ('Workspace settings', (
        ('users', 'Team management', 'team:directory'),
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


def owner_counts():
    from billing.trials import pending
    from operations.models import CapacityNotice
    # Package shortfalls also raise alerts. The badge is specifically for customers
    # who attempted to add accounts, independent of how many slots they need.
    counts = CapacityNotice.objects.filter(resolved_at=None).aggregate(
        alerts=Count('pk'),
        hosting=Count('owner_id', distinct=True, filter=Q(stage='account', owner__is_superuser=False)))
    counts['trials'] = pending().count()
    return counts


@never_cache
@require_GET
def queue_counts(request):
    from billing.portal import access
    denied = access(request, root=True)
    if denied:
        return denied
    counts = owner_counts()
    return JsonResponse({'trials': counts['trials'], 'hosting': counts['hosting']})


def panel_navigation(request):
    if not request.user.is_authenticated:
        return {}
    if getattr(request, 'team', None):
        from team.views import navigation
        return navigation(request)
    owner = request.user.is_superuser
    section = request.path.strip('/').split('/')[0]
    if request.path == reverse('manage-customer-access'):
        section = 'customer-access'
    if request.path.startswith(reverse('manage-policies')):
        section = 'policies'
    from billing.presentation import billing_summary
    from operations.models import PlatformControl
    items = destinations(owner, request.path)
    if owner:
        from team.services import primary
        # This flag only trims the menu. The owner actions recheck authority.
        if getattr(request.user, '_earlier_owner', None) is not False and not primary(request.user):
            restricted = {reverse('team:directory'), reverse('telegram-channel'), reverse('marketing:overview'),
                          reverse('customer-emails')}
            items = [item for item in items if item['url'] not in restricted]
    counts = owner_counts() if owner else {}
    if owner:
        queues = {reverse('trial-queue'): ('trials', 'pending trial requests'),
                  reverse('hosting-overview'): ('hosting', 'customers waiting for account setup')}
        for item in items:
            if item['url'] in queues:
                queue, description = queues[item['url']]
                item['badge'] = {'queue': queue, 'count': counts[queue], 'description': description}
    active_group = next((item['group'] for item in items if item['active']), '')
    entry_pause = (section in ('accounts','overview','controllers','trades') and request.path != reverse('owner-close-all')
                   and PlatformControl.objects.filter(pk=1,entries_blocked=True).exists())
    return dict(panel_nav=items, panel_active_group=active_group, panel_owner=owner, panel_section=section, panel_entry_pause=entry_pause,
                panel_billing=billing_summary(request.user, viewer=request.user), hosting_alert=bool(counts.get('alerts')))
