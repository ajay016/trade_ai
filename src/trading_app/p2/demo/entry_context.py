"""Causal entry anchors shared by provisional parent and detail resolution."""
from trading_app.p2.shadow.inputs import timestamp
from trading_app.p2.signals.management import conflicting_management_revision
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.signals.workflow import understand

CONTEXT_SECONDS = 300  # Existing workflow add/hedge context window, not quote age.


def latest(controller, row):
    """Return the last entry-bearing source, including rejected/edited barriers.

    Publication order alone is insufficient: a message not received yet cannot
    select a target. Same-second Telegram posts use their channel message order.
    """
    current = row['observation']
    boundary = (timestamp(current.get('edited_at') or current['published_at']),
                current['message_id'])
    found = []
    for prior in controller.journal.rows.values():
        obs = prior['observation']
        if (prior['key'] == row['key'] or prior['provider_id'] != row['provider_id']
                or obs['chat_id'] != current['chat_id'] or not obs.get('published_at')
                or timestamp(obs['observed_at']) > timestamp(current['observed_at'])):
            continue
        order = (timestamp(obs.get('edited_at') or obs['published_at']), obs['message_id'])
        if order >= boundary:
            continue
        intent = understand(observation_from_row(prior), prior['provider_id'])
        # A complete signal rejected for invalid prices still supersedes older
        # context. Its later correction may remain unexecuted; do not redirect
        # an unscoped close to the older surviving position in that case.
        rejected_contract=(prior.get('signal_parse') or {}).get('reason')=='INVALID_PRICE_GEOMETRY'
        if rejected_contract or any(o.action in ('ENTRY', 'PRECURSOR', 'ADD', 'HEDGE') for o in intent.operations):
            found.append((order, prior))
    if not found:
        return None
    prior = max(found, key=lambda item: item[0])[1]
    if conflicting_management_revision(controller.journal, prior):
        raise ValueError('P2_LINKED_ENTRY_CONTEXT_REVISED')
    return prior
