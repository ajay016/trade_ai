"""Shared navigation only; no database queries or operational actions."""
def panel_navigation(request):
    if not request.user.is_authenticated:return {}
    owner=request.user.is_superuser
    items=[('overview','Overview','◈'),('accounts','Accounts','▣'),('trades','Trades & reports','↗')]
    items += [('users','Customers','◎'),('packages','Plans & payments','◇'),('incidents','Activity & incidents','≋'),('controllers','Operations','⌘')] if owner else [('subscription','Subscription','◇'),('notifications','Activity','≋'),('profile','Profile','◎')]
    items += [('help','Help & readiness','?')]
    section=request.path.strip('/').split('/')[0]
    return {'panel_nav':[dict(key=k,label=label,icon=icon,active=section==k) for k,label,icon in items],
            'panel_owner':owner,'panel_section':section}
