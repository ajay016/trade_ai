"""Pure server selection. Input order is permanent server registration order."""
import json
from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass

from django.utils.crypto import salted_hmac


@dataclass
class Placement:
    state: str
    layout: dict
    target: int

    def snapshot(self, hosts):
        return [{'id': str(host.pk), 'name': host.name, 'label': host.label,
                 'slots': self.layout[host.pk]} for host in hosts if self.layout.get(host.pk)]

    def token(self, scope):
        # Bind the decision to the reviewed entitlement and exact host quantities.
        data = [scope, self.state, self.target, [(str(k),v) for k,v in self.layout.items()]]
        return salted_hmac('tradehum.placement', json.dumps(data, default=str), algorithm='sha256').hexdigest()


def next_owner_placement(room, installed, held):
    """Move unused promises together when possible. Keep them in place on a split."""
    total = sum(installed.values()) + sum(held.values()) + 1
    decision = choose(total, room, installed, held)
    if decision.state == 'waiting':
        decision = choose(total, room, installed + held, Counter(), review=True)
    return decision


def choose(target, free, fixed, promises, *, review=False):
    """Count this customer's movable reservations as reusable, never physical slots."""
    room = {host: count + promises[host] for host, count in free.items()}
    fixed = Counter({host: n for host, n in fixed.items() if n})
    remaining = target - sum(fixed.values())
    # A private terminal, including a parked one, can only resume on its original host.
    if len(fixed) == 1:
        home = next(iter(fixed))
        if home in room and room[home] >= remaining:
            return Placement('single', {home: target}, target)
    if not fixed and len(promises) == 1:
        home = next(iter(promises))
        if room.get(home, 0) >= target:
            return Placement('single', {home: target}, target)
    for host, count in room.items():
        if count + fixed[host] >= target:
            return Placement('transfer' if fixed else 'single', {host: target}, target)
    if not review or remaining < 0 or any(host not in room for host in fixed):
        return Placement('waiting', {}, target)
    # Use the fewest extra machines. Among equally short layouts use the
    # earliest possible registration at every step, even if a newer host is larger.
    layout = fixed.copy()
    for host in room:
        if host not in fixed:
            continue
        take = min(remaining, room[host])
        if take > 0:
            layout[host] += take
            remaining -= take
    extra = {h:n for h,n in room.items() if h not in fixed and n > 0}
    sizes = sorted(extra.values())
    count = total = 0
    while total < remaining and count < len(sizes):
        count += 1
        total += sizes[-count]
    if total < remaining:
        return Placement('waiting', {}, target)
    for host, size in extra.items():
        if remaining <= 0:
            break
        sizes.pop(bisect_left(sizes, size))
        # Skip an early, small host only when it would require another host.
        if size + (sum(sizes[1-count:]) if count > 1 else 0) < remaining:
            continue
        layout[host] = min(remaining, size)
        remaining -= layout[host]
        count -= 1
    if remaining or len(layout) < 2:
        return Placement('waiting', {}, target)
    return Placement('split', {h: layout[h] for h in room if layout[h]}, target)
