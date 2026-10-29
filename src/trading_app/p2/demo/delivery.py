"""Fresh first-observed edits without rewriting original source evidence."""
from trading_app.p2.shadow.inputs import timestamp


def live_snapshot(observation):
    if observation['capture_mode'] != 'LIVE_CAPTURE':
        return False
    if observation['kind'] == 'NEW' and not observation.get('edited_at'):
        return True
    if observation['kind'] not in ('NEW','EDIT') or not observation.get('edited_at'):
        return False
    # Editing never resets publication age; downstream gates use published_at.
    return (timestamp(observation['published_at']) <= timestamp(observation['edited_at'])
            <= timestamp(observation['observed_at']))


def delivery_blocker(journal, row, started_at):
    obs = row['observation']
    if not live_snapshot(obs):
        return 'NOT_FRESH_LIVE_MESSAGE'
    # Telegram can deliver a first NEW event after the provider already edited
    # it. Treat that snapshot like a first EDIT, preserving chronology and the
    # prior-snapshot ban instead of rejecting solely on transport event type.
    if obs.get('edited_at'):
        if timestamp(obs['published_at']) < started_at:
            return 'EDIT_PREDATES_SESSION'
        # Even identical earlier versions must not be replayed as instructions.
        if any(r['key'] == row['key'] and r['revision'] != row['revision']
               for r in journal.rows.values()):
            return 'EDIT_HAS_PRIOR_SNAPSHOT'
    return None
