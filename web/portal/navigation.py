"""Shared panel navigation."""
def panel_navigation(request):
    if not request.user.is_authenticated:return {}
    owner=request.user.is_superuser
    items=[('overview','Overview','◈'),('accounts','Accounts','▣'),('trades','Trades & reports','↗')]
    items += [('users','Customers','◎'),('packages','Plans & payments','◇'),('incidents','Activity & incidents','≋'),('controllers','Operations','⌘')] if owner else [('offers','Packages','◇'),('subscription','Subscription','◇'),('notifications','Activity','≋'),('profile','Profile','◎')]
    items += [('help','Help & readiness','?')]
    section=request.path.strip('/').split('/')[0]
    from billing.presentation import billing_summary
    summary=billing_summary(request.user,viewer=request.user)
    return {'panel_nav':[dict(key=k,label=label,icon=icon,url='/billing/' if k=='subscription' else '/billing/offers/' if k=='offers' else f'/{k}/',
                             active=(k=='offers' and request.path=='/billing/offers/') or section==k or (not owner and k=='subscription' and section=='billing' and request.path!='/billing/offers/')) for k,label,icon in items],
            'panel_owner':owner,'panel_section':section,'panel_billing':summary}
