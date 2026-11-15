"""Shared navigation and public signup choices; no operational actions."""
def panel_navigation(request):
    if request.path.rstrip('/')=='/register':
        from billing.models import PackageVersion,BillingPolicy
        policy=BillingPolicy.objects.filter(pk=1).first() or BillingPolicy()
        return {'signup_packages':PackageVersion.objects.filter(active=True).order_by('name')[:100],'signup_policy':policy}
    if not request.user.is_authenticated:return {}
    owner=request.user.is_superuser
    items=[('overview','Overview','◈'),('accounts','Accounts','▣'),('trades','Trades & reports','↗')]
    items += [('users','Customers','◎'),('packages','Plans & payments','◇'),('incidents','Activity & incidents','≋'),('controllers','Operations','⌘')] if owner else [('subscription','Subscription','◇'),('notifications','Activity','≋'),('profile','Profile','◎')]
    items += [('help','Help & readiness','?')]
    section=request.path.strip('/').split('/')[0]
    from billing.presentation import billing_summary
    summary=billing_summary(request.user,viewer=request.user)
    return {'panel_nav':[dict(key=k,label=label,icon=icon,url='/billing/' if k=='subscription' else f'/{k}/',
                             active=section==k or (not owner and k=='subscription' and section=='billing')) for k,label,icon in items],
            'panel_owner':owner,'panel_section':section,'panel_billing':summary}
