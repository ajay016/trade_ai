"""Full-match provider update forms; reported profit never becomes execution evidence."""

import re


def provider_update(lines, number):
    # Reviewed cancellation requires a native reply in parser.py. It cannot
    # cancel another pending order merely because its direction matches.
    cancel = [x.rstrip('.!') for x in lines]
    if len(cancel)==1:
        short=re.fullmatch(r'REMOVE (?:THE )?(BUY|SELL)[ -]LIMIT',cancel[0])
        if short:return {'action':'CANCEL','side':short[1]}
    if cancel in (["REMOVE THE GOLD SELL LIMIT WHICH WE SET LAST NIGHT"],
                  ["REMOVE THE GOLD SELL LIMIT WHICH WE SET LAST NIGHT",
                   "GOLD IS FORMING HIGHER SUPPORT HERE"]):
        return {"action": "CANCEL", "side": "SELL"}
    if len(lines) in (2, 3):
        claim = re.fullmatch(r"TP ([1-6])(?: & ([1-6]) ARE BOTH| IS) HIT", lines[0])
        profit = re.fullmatch(rf"\+ {number} PIPS PROFIT(?: SECURED)?(?: AS WE USED DOUBLE LOTSIZE)?", lines[1])
        move = len(lines) == 3 and lines[2] in ("MOVE YOUR SL BACK TO ENTRY.", "MOVE SL TO ENTRY")
        if claim and profit and (len(lines) == 2 or move):
            targets = [int(v) for v in claim.groups() if v]
            if targets != sorted(set(targets)):
                return {"action": "COMPOUND_UPDATE", "reason_override": "INVALID_TARGET_CLAIM"}
            ops = tuple(("TP_CLAIM", str(t)) for t in targets)
            if move:
                ops += (("MOVE_SL_TO_ENTRY", None),)
            return {"action": "COMPOUND_UPDATE", "operations": ops}
    if len(lines) == 1:
        match = re.fullmatch(rf"MOVE GOLD STOPLOSSES ONE MORE TIME TO ({number})\.", lines[0])
        if match:
            return {"action": "AMEND_SL", "stop_loss": match[1]}
        # The explicit reply supplies identity. A mentioned price is never used
        # to guess a signal; the profit figure is not our P&L.
        match = re.fullmatch(rf"CLOSE THE EXTRA GOLD SELLS FROM ({number}) HERE WITH \+ {number} PIPS PROFIT\.", lines[0])
        if match:
            return {"action": "CLOSE", "side": "SELL", "symbol": "XAUUSD",
                    "entry_low": match[1], "entry_high": match[1]}
    if lines == ["CLOSE ALL GOLD SELL POSITIONS IF YOU HAVE THEM.", "WE GO BACK TO BUYS."] or \
            lines == ["CLOSE GOLD WITH A SMALL LOSS.", "WE GONNA BE CREATIVE."]:
        return {"action": "CLOSE", "reason_override": "AMBIGUOUS_GLOBAL_SCOPE"}
    return None
