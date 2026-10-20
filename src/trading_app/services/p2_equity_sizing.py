"""Preview the owner's equity tiers offline. Does not configure or start trading."""
import argparse
import json

from trading_app.p2.demo.equity_sizing import TIERS, freeze
from trading_app.p2.shadow.inputs import number


def preview(equity, stop_distance=None, contract_size=None):
    result=freeze(equity)
    result.update(orders_enabled=False,settings_changed=False,
                  provisional_price_distances=dict(sl='20',tp1='5',tp2='10'))
    if (stop_distance is None)!=(contract_size is None):
        raise ValueError('Specify both --stop-distance and --contract-size')
    if stop_distance is not None:
        loss=number(stop_distance,positive=True)*number(contract_size,positive=True)*number(result['lots_per_allocation'])
        result.update(illustrative_loss_per_allocation=str(loss),
                      illustrative_loss_both_allocations=str(loss*2),
                      illustration_only='EXCLUDES_COSTS_GAPS_AND_SLIPPAGE_NOT_A_BROKER_QUOTE')
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--equity')
    parser.add_argument('--stop-distance')
    parser.add_argument('--contract-size')
    args=parser.parse_args(argv)
    try:
        result=(preview(args.equity,args.stop_distance,args.contract_size) if args.equity else
                dict(tiers=[dict(min_equity=e,lot_per_allocation=v) for e,v in TIERS],
                     orders_enabled=False,settings_changed=False))
        if args.equity is None and (args.stop_distance or args.contract_size):
            parser.error('--equity is required for an illustration')
        print(json.dumps(result,indent=2))
        return 0
    except (ValueError,TypeError) as error:
        parser.error(str(error))


if __name__=='__main__':
    raise SystemExit(main())
