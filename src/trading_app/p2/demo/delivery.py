"""Fresh first-observed edits without rewriting original source evidence."""
from trading_app.p2.shadow.inputs import timestamp


def live_snapshot(observation):
    if observation['capture_mode'] != 'LIVE_CAPTURE':
        return False
    if observation['kind'] == 'NEW':
        return not observation.get('edited_at')
    if observation['kind'] != 'EDIT' or not observation.get('edited_at'):
        return False
    # Editing never resets publication age; downstream gates use published_at.
    return (timestamp(observation['published_at']) <= timestamp(observation['edited_at'])
            <= timestamp(observation['observed_at']))


def delivery_blocker(journal, row, started_at):
    obs = row['observation']
    if not live_snapshot(obs):
        return 'NOT_FRESH_LIVE_MESSAGE'
    if obs['kind'] == 'EDIT':
        if timestamp(obs['published_at']) < started_at:
            return 'EDIT_PREDATES_SESSION'
        # Even identical earlier versions must not be replayed as instructions.
        if any(r['key'] == row['key'] and r['revision'] != row['revision']
               for r in journal.rows.values()):
            return 'EDIT_HAS_PRIOR_SNAPSHOT'
    return None
