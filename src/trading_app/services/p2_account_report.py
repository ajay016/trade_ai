"""Build a private local HTML overview from saved P2 reports. No connections/orders."""
from datetime import UTC, datetime
from html import escape
import json
from pathlib import Path

from trading_app.p2.config import local_path
from trading_app.p2.storage.journal import WriterLock
from trading_app.p2.recorder import read_status


def saved(root, name):
    path = local_path(root, 'data/p2/' + name)
    if not path.exists():
        return {}
    if path.stat().st_size > 100_000:
        raise ValueError('P2_REPORT_INPUT_TOO_LARGE')
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise ValueError('P2_REPORT_INPUT_INVALID')
    return value


def render(proposal, shadow, now, account=None, controller=None, approved=False):
    """Whitelist display fields: no credentials, raw messages, login IDs or deals."""
    def text(value):
        return escape(str(value if value is not None else 'Not available'))

    account = account or {}
    controller = controller or {}
    if controller.get('last_reconciled_at') and controller['last_reconciled_at'] >= account.get('checked_at', ''):
        account = account | {k: controller.get(k) for k in (
            'balance_usd', 'equity_usd', 'realized_net_usd', 'tracked_profit_usd',
            'tracked_commission_usd', 'tracked_swap_usd', 'tracked_fee_usd')}
        account.update(status=controller.get('status'), checked_at=controller['last_reconciled_at'],
                       error=controller.get('last_error'))
    draft = proposal.get('proposal', {})
    if not isinstance(draft, dict):
        raise ValueError('P2_REPORT_PROPOSAL_INVALID')
    settings = [
        ('Broker / instrument', 'Exness demo / ' + str(draft.get('broker_symbol', 'Not configured'))),
        ('Owner-selected starting balance', '100 USD; broker balance checked separately'),
        ('Size per allocation', 'Equity tiers; freeze one tier for both TP allocations'
         if draft.get('lots_per_allocation')=='EQUITY_TIERS_V1'
         else str(draft.get('lots_per_allocation', 'Not configured')) + ' lot; two equal allocations'),
        ('Positions per signal', 'TP1 allocation + TP2 allocation; active groups limited by signed concurrency policy'),
        ('Stop policy (last run)', 'Keep provider SL when pair loss is at most 90% equity; otherwise cap distance at 32; no skip30'
         if controller.get('stop_policy') == 'EQUITY90_SL32_V1' else 'Keep SL up to 20 units; cap below 30; skip 30 or more'
         if controller.get('stop_policy') == 'SL20_SKIP30_V1' else 'Cap an over-limit SL below $500 equity; keep provider SL at $500 or more'
         if controller.get('stop_policy') == 'CAP_BELOW_500_V1' else 'Keep the original provider SL on both allocations'),
        ('Configured stop policy for next run', 'EQUITY90_SL32_V1: provider SL within 90% equity, otherwise distance cap32; no skip30'
         if draft.get('max_combined_risk_usd')=='EQUITY90_SL32_V1' else 'SL20_SKIP30_V1: keep up to 20; cap below 30; skip 30 or more'
         if draft.get('max_combined_risk_usd')=='SL20_SKIP30_V1' else 'Provider SL; early calls temporarily SL20 / TP1 5 / TP2 10 price units'
         if draft.get('max_combined_risk_usd')=='PROVIDER_SL_V1'
         else proposal.get('configured_stop_policy', 'KEEP_ORIGINAL_SL')),
        ('Channel management on next run', proposal.get('configured_management_policy','DISABLED')),
        ('Runner stop policy (last run)',controller.get('runner_stop_policy','ORIGINAL_STOP')),
        ('Replacement policy on next run',proposal.get('configured_replacement_mode','DISABLED')),
        ('Estimated combined stop-risk limit', 'Provider SL; no fixed USD cap; funding checks remain'
         if draft.get('max_combined_risk_usd') in ('PROVIDER_SL_V1','SL20_SKIP30_V1','EQUITY90_SL32_V1')
         else str(draft.get('max_combined_risk_usd'))+' USD'),
        ('Cumulative loss restriction on next run', 'Removed by owner', 'Loss history is retained for reporting'),
        ('Cumulative loss restriction (last run)', controller.get('cumulative_loss_gate', 'OLD_OR_UNKNOWN_RUNTIME; restart to load signal-risk-4')),
        ('Maximum quoted spread', draft.get('max_spread'), 'gold price units'),
        ('Maximum entry distance', draft.get('max_entry_deviation'), 'gold price units from the entry zone'),
        ('Adverse slippage allowance', draft.get('slippage_buffer'), 'gold price units'),
        ('Assumed cost buffer per signal', draft.get('cost_buffer_usd'), 'USD; not measured commission'),
        ('Maximum publication age at entry', draft.get('max_signal_age_seconds'), 'seconds; delivery allowance, not a prediction'),
        ('Maximum processing time after receipt', draft.get('max_processing_age_seconds', '10'), 'seconds; separate from delivery delay'),
        ('Maximum quote age', draft.get('max_quote_age_seconds'), 'seconds'),
    ]
    rows = ''.join('<tr><th>' + text(row[0]) + '</th><td>' + text(row[1]) +
                   (' ' + text(row[2]) if len(row) > 2 else '') + '</td></tr>' for row in settings)
    metrics = [('Initial signals checked', shadow.get('evaluated_initial_signals')),
               ('Passed request checks', shadow.get('passed_initial_signals')),
               ('Orders sent in that run', shadow.get('orders_sent'))]
    cards = ''.join('<article><span>' + text(label) + '</span><strong>' + text(value) + '</strong></article>'
                    for label, value in metrics)
    reasons = shadow.get('reasons', {})
    if not isinstance(reasons, dict):
        raise ValueError('P2_REPORT_REASONS_INVALID')
    reason_rows = ''.join('<tr><th>' + text(k) + '</th><td>' + text(v) + '</td></tr>'
                          for k, v in sorted(reasons.items()))
    controller_reasons = ''.join('<tr><th>' + text(k) + '</th><td>' + text(v) + '</td></tr>'
                                 for k, v in sorted(controller.get('reasons', {}).items()))
    return '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>P2 · My demo account</title><style>
*{box-sizing:border-box}body{margin:0;background:#f3f5f7;color:#192c3d;font:16px/1.6 system-ui,sans-serif}
main{max-width:1100px;margin:auto;padding:36px 24px}header{border-bottom:1px solid #cdd6df;padding-bottom:22px}
h1{font-size:36px;line-height:1.2;margin:12px 0}h2{font-size:22px;margin-top:0}p{margin:10px 0}
.tag{display:inline-block;background:#dfeee8;color:#14583e;padding:5px 12px;border-radius:20px;font-size:13px}
.muted,span{color:#526574}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin:24px 0}
article,section{background:white;border:1px solid #dce3e9;border-radius:12px;padding:22px}section{margin:20px 0}
strong{display:block;font-size:32px}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:11px 8px;border-bottom:1px solid #e7ebef}
th{font-weight:500;width:48%}.note{border-left:4px solid #a86a13;padding:12px 18px;background:#fff6e6}
code{word-break:break-word;font-size:13px}@media(max-width:650px){.cards{grid-template-columns:1fr}main{padding:20px 12px}h1{font-size:29px}}
</style><main><header><span class="tag">LOCAL · OWNER DEMO · READ ONLY</span>
<h1>My demo account</h1><p class="muted">P2 signal checks and account reporting</p>
<p>Generated ''' + text(now.isoformat()) + ''' · UTC</p></header>
<p class="note">This is a saved snapshot, not a live monitor. No trading or approval buttons are enabled.
Refresh your browser to read the latest saved page. While running, the controller rebuilds it about every 15 seconds.</p><div class="cards">''' + cards + '''</div>
<section><h2>Automatic demo controller</h2><table>
<tr><th>Settings approval</th><td>''' + ('Approved' if approved else 'Not approved') + '''</td></tr>
<tr><th>Last recorded state</th><td>''' + text(controller.get('state')) + '''</td></tr>
<tr><th>Mode</th><td>''' + text(controller.get('mode')) + '''</td></tr>
<tr><th>Message handling version</th><td>''' + text(controller.get('controller_version', 'Older process: restart required')) + '''</td></tr>
<tr><th>Latest message decision</th><td>''' + text(controller.get('last_message_decision')) + '''</td></tr>
<tr><th>Report cleanup waiting for a file to unlock</th><td>''' + text(controller.get('report_cleanup_pending', [])) + '''</td></tr>
<tr><th>Confirmed-fill warnings</th><td>''' + text(controller.get('execution_warnings', {})) + '''</td></tr>
''' + controller_reasons + '''
<tr><th>Run duration</th><td>''' + text('Until stopped (or a fault)' if controller.get('run_mode') == 'CONTINUOUS' else controller.get('session_expires_at')) + '''</td></tr>
<tr><th>Heartbeat age at page generation (seconds)</th><td>''' + text(controller.get('heartbeat_age_seconds')) + '''</td></tr>
<tr><th>New orders enabled at page generation</th><td>''' + text(controller.get('orders_enabled', False)) + '''</td></tr>
<tr><th>Stop requested</th><td>''' + text(controller.get('stop_requested', False)) + '''</td></tr>
<tr><th>Last controller heartbeat (UTC)</th><td>''' + text(controller.get('heartbeat_at')) + '''</td></tr>
<tr><th>Submission attempts (cumulative)</th><td>''' + text(controller.get('submission_attempts_total')) + '''</td></tr>
<tr><th>Pending entry policy</th><td>''' + text(controller.get('pending_policy', 'DISABLED')) + '''</td></tr>
<tr><th>Current run replacement mode</th><td>''' + text(controller.get('replacement_mode', 'DISABLED')) + '''</td></tr>
<tr><th>Replacement transactions</th><td>''' + text(controller.get('replacement_states', {})) + '''</td></tr>
<tr><th>Pending orders waiting at broker</th><td>''' + text(controller.get('pending_order_count')) + '''</td></tr>
<tr><th>Controller issue</th><td>''' + text(controller.get('last_error') or 'None reported') + '''</td></tr>
</table><p>The first qualifying fresh signal completes a no-order rehearsal. Later eligible signals may place demo orders while the approved controller runs. This saved page does not prove the process is currently running.</p></section>
<section><h2>Latest shadow session</h2><table>
<tr><th>Recorded state</th><td>''' + text(shadow.get('state')) + '''</td></tr>
<tr><th>Session started (UTC)</th><td>''' + text(shadow.get('started_at')) + '''</td></tr>
<tr><th>Last saved heartbeat (UTC)</th><td>''' + text(shadow.get('heartbeat_at')) + '''</td></tr>
<tr><th>Telegram connected at least once</th><td>''' + text(shadow.get('telegram_connected_once')) + '''</td></tr>
<tr><th>Fresh-signal rehearsal verified</th><td>''' + text(shadow.get('fresh_signal_shadow_verified')) + '''</td></tr>
<tr><th>Last reported error</th><td>''' + text(shadow.get('last_error') or 'None reported') + '''</td></tr></table>
<p>Zero signals checked means this run has no signal decision evidence. Passing request checks does not mean a trade filled or won.</p>
''' + ('<table>' + reason_rows + '</table>' if reason_rows else '') + '''</section>
<section><h2>Prospective exit comparison</h2><p><a href="../exit_comparison/index.html">VIP TP1/TP2 actual results versus TP1-only simulation</a>. Updated automatically while the new controller runs; no extra trades.</p></section>
<section><h2>Dynamic management audit</h2><p><a href="../management_audit/index.html">Channel instructions, allocation actions and saved confirmations</a>. Generate with p2_management_audit; its optional watcher refreshes separately from trading.</p></section>
<section><h2>Actual trading results</h2><table>
<tr><th>Last account inspection</th><td>''' + text(account.get('status')) + ' · ' + text(account.get('checked_at')) + '''</td></tr>
<tr><th>Inspection issue</th><td>''' + text(account.get('error') or 'None reported') + '''</td></tr>
<tr><th>Observed balance (USD)</th><td>''' + text(account.get('balance_usd')) + '''</td></tr>
<tr><th>Matches requested $100 starting balance</th><td>''' + text(account.get('balance_matches_requested_start')) + '''</td></tr>
<tr><th>Tracked realized trading profit / loss (USD)</th><td>''' + text(account.get('tracked_profit_usd')) + '''</td></tr>
<tr><th>Open-position profit / loss</th><td>Not available</td></tr>
<tr><th>Tracked broker commission (signed USD)</th><td>''' + text(account.get('tracked_commission_usd')) + '''</td></tr>
<tr><th>Tracked broker fees (signed USD)</th><td>''' + text(account.get('tracked_fee_usd')) + '''</td></tr>
<tr><th>Tracked swap / financing (signed USD)</th><td>''' + text(account.get('tracked_swap_usd')) + '''</td></tr>
<tr><th>Tracked net broker result, before service charge (USD)</th><td>''' + text(account.get('realized_net_usd')) + '''</td></tr>
<tr><th>Platform service charge</th><td>Not configured or collected</td></tr>
<tr><th>Net result after all charges</th><td>Not calculated</td></tr></table>
<p>Unknown charges are not zero. Not measured until broker execution evidence exists.
Negative signed broker amounts are debits. Only this program's tracked deals are reported.
Historical simulations are separate evidence and are not displayed as account earnings.</p></section>
<section><h2>Demo limits — ''' + ('approved' if approved else 'not approved') + '''</h2><table>''' + rows + '''</table>
<p>The saved size is per allocation. With 0.01 lot each, TP1 + TP2 total 0.02 lots.
Risk estimates do not guarantee a maximum realized loss. This page cannot approve or activate trading.</p></section>
<section><h2>What comes next</h2><p>The foreground demo controller is implemented.
Connect the approved demo account, complete the fresh-signal rehearsal and inspect
the first subsequent eligible demo trade. No live-money execution is enabled.</p>
<p>Later: each user gets a private account report, independent risk controls and execution records.
One shared signal does not guarantee identical trades or returns across accounts.</p></section>
<footer class="muted">Local report only · No external scripts, analytics or network requests</footer></main></html>'''


def build(root):
    if not (root / 'pyproject.toml').is_file():
        raise ValueError('P2_RUN_FROM_REPOSITORY_ROOT')
    target = local_path(root, 'data/p2/reports/account/index.html')
    with WriterLock(local_path(root, '.secrets/p2/account_report.lock')):
        approval_path = local_path(root, 'data/p2/demo/owner_demo/approval.json')
        proposal = saved(root, 'demo/settings.proposed.json')
        approved = False
        if approval_path.exists():
            from trading_app.p2.demo.controller import unseal
            value = unseal(approval_path, local_path(root, '.secrets/p2/owner_demo.key').read_bytes())
            approved = value.get('settings_digest') == proposal.get('settings_digest')
        from trading_app.services.p2_demo_run import paths, draft, stop_cap_approved
        if approved and stop_cap_approved(paths(root),draft(root),local_path(root,'.secrets/p2/owner_demo.key').read_bytes()):
            proposal['configured_stop_policy']='CAP_BELOW_500_V1 (below $500 equity)'
        if approved:
            from trading_app.services.p2_demo_run import replacement_mode
            proposal['configured_replacement_mode']=replacement_mode(paths(root),draft(root),local_path(root,'.secrets/p2/owner_demo.key').read_bytes())
            from trading_app.services.p2_demo_run import management_approved
            if management_approved(paths(root),draft(root),local_path(root,'.secrets/p2/owner_demo.key').read_bytes()):
                proposal['configured_management_policy']='CHANNEL_MANAGEMENT_V1'
        controller = read_status(local_path(root, 'data/p2/reports/demo_controller.json'))
        if controller.get('state') not in ('CONNECTED_IDLE', 'RECORDING'):
            controller['orders_enabled'] = False
        if local_path(root, 'data/p2/demo/owner_demo/stop_request.json').exists():
            controller.update(stop_requested=True, orders_enabled=False)
        page = render(proposal, saved(root, 'reports/demo_shadow.json'), datetime.now(UTC),
                      saved(root, 'reports/demo_account.json'), controller, approved)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix('.tmp')
        temporary.write_text(page, encoding='utf-8')
        temporary.replace(target)
    return target


def main():
    try:
        print('P2_ACCOUNT_REPORT_READY: ' + str(build(Path.cwd().resolve())))
        return 0
    except Exception:
        print('P2_ACCOUNT_REPORT_FAILED: check saved reports; private details suppressed')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
