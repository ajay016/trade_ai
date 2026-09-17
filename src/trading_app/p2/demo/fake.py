"""Invented broker for execution fault tests. No native imports or connections."""
from copy import deepcopy


class FakeBroker:
    def __init__(self,snapshot,behaviors=()):
        self.facts=deepcopy(snapshot); self.behaviors=list(behaviors)
        self.requests=[]; self.results={}; self.check_ok=True

    def snapshot(self):
        return deepcopy(self.facts)

    def check(self,request):
        return self.check_ok

    def submit(self,request):
        self.requests.append(deepcopy(request))
        behavior=self.behaviors.pop(0) if self.behaviors else 'filled'
        if behavior=='reject':
            return {'status':'REJECTED'}
        result={**request,'status':'FILLED'}
        if behavior=='partial': result['volume']=str(float(request['volume'])/2)
        if behavior=='unprotected': result['sl']='0'
        if behavior=='slippage': result['price']=str(float(request['price'])+(1 if request['side']=='BUY' else -1))
        self.results[request['client_key']]=result
        self.facts['positions'].append(deepcopy(request))
        if behavior=='lost_ack':
            raise TimeoutError('SYNTHETIC_LOST_ACK')
        return deepcopy(result)

    def evidence(self,request):
        return deepcopy(self.results.get(request['client_key'],{'status':'UNKNOWN'}))

    def settle(self,allocation):
        for key,result in self.results.items():
            if result['allocation']==allocation:
                result.update(status='CLOSED',history_verified=True)
                self.facts['positions']=[p for p in self.facts['positions'] if p['client_key']!=key]
