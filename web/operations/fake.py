"""In-memory acceptance fixture. No MT5, sockets, subprocesses or real account access."""
from dataclasses import dataclass, field
from django.core.exceptions import ValidationError
from .services import begin_dispatch, acknowledge
from .models import ExecutionCommand


class UnknownAcknowledgement(Exception):
    pass


class RejectedBeforeSend(Exception):
    pass


@dataclass
class FakeBroker:
    account_id: str
    positions: dict = field(default_factory=dict)
    pending: dict = field(default_factory=dict)
    mode: str = "ok"
    actions: list = field(default_factory=list)

    def flatten(self):
        if self.mode == "reject":
            raise RejectedBeforeSend
        # Root close-all includes manually opened positions and pending orders.
        self.actions.append("cancel_pending")
        self.pending.clear()
        self.actions.append("close_positions")
        self.positions.clear()
        if self.mode == "lost_ack":
            raise UnknownAcknowledgement
        if self.mode == "late_fill":
            self.positions["late-fill"] = {"origin": "manual", "volume": "0.02"}
        if self.mode == "crash":
            raise RuntimeError("Synthetic failure after action")
        return not self.positions and not self.pending


def run_fake(command_id, worker, epoch, broker):
    # Exact fixture type deliberately prevents plugging a real adapter into this
    # experimental runner by subclassing; real execution requires its own review.
    if type(broker) is not FakeBroker:
        raise ValidationError("Only the in-memory fake broker is supported")
    target = ExecutionCommand.objects.get(pk=command_id)
    if str(target.account_id) != str(broker.account_id):
        raise ValidationError("Fake broker belongs to a different account")
    command = begin_dispatch(command_id, worker, epoch)
    if command is None:
        return target
    try:
        if command.batch.action == "close_all":
            flat = broker.flatten()
            state, code = ("acknowledged", "SIMULATION_FLAT_CONFIRMED") if flat else ("uncertain", "SIMULATION_NOT_FLAT")
        else:
            state, code = "acknowledged", "SIMULATION_SNAPSHOT_RECORDED"
    except RejectedBeforeSend:
        state, code = "failed", "SIMULATION_REJECTED_NO_SEND"
    except UnknownAcknowledgement:
        state, code = "uncertain", "SIMULATION_ACK_UNKNOWN"
    except Exception:
        state, code = "uncertain", "SIMULATION_WORKER_EXCEPTION"
    snapshot = {"positions":len(broker.positions), "pending":len(broker.pending)} if state == "acknowledged" else None
    return acknowledge(command_id, worker, epoch, state, code, snapshot=snapshot)
