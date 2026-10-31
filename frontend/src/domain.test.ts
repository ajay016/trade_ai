import {describe,it,expect} from 'vitest';
import {priceForSlots,navigation,money} from './domain';
describe('dashboard contract',()=>{
  it('bills a full bundle even for one slot',()=> {expect(priceForSlots(1,100,4)).toBe(100);expect(priceForSlots(4,100,4)).toBe(100);expect(priceForSlots(5,100,4)).toBe(200)});
  it('supports per-account pricing',()=>expect(priceForSlots(5,25,1)).toBe(125));
  it('rejects invalid slot counts',()=>{for(const n of [0,-1,1.5,NaN,1001])expect(()=>priceForSlots(n,25,1)).toThrow()});
  it('keeps customer navigation free of root operations',()=>{expect(navigation('customer')).not.toContain('controllers');expect(navigation('customer')).not.toContain('users')});
  it('formats negative and zero results',()=>{expect(money(-12.4)).toBe('-$12.40');expect(money(0)).toBe('$0.00')});
});
