export type Role = 'customer' | 'root';
export type Account = {id:string; label:string; broker:string; masked_login:string; environment:string; status:string};
export type User = {id:string; username:string; role:Role; timezone:string};
export const money = (value:number) => new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(value);
export function priceForSlots(slots:number, price:number, bundle:number):number {
  if (!Number.isInteger(slots) || slots < 1 || slots > 1000 || price < 0 || !Number.isInteger(bundle) || bundle < 1) throw Error('Invalid package inputs');
  return Math.ceil(slots / bundle) * price;
}
export function navigation(role:Role) {
  return role === 'root' ? ['overview','incidents','users','accounts','trades','packages','subscription','controllers','help'] : ['overview','accounts','trades','subscription','notifications','help','profile'];
}
export const titles:Record<string,string> = {overview:'Overview',accounts:'Accounts',trades:'Trades & reports',subscription:'Subscription',notifications:'Notifications',help:'Help & status',profile:'Profile',incidents:'Incidents',users:'Users',packages:'Packages',controllers:'Controllers',more:'More'};
export const fixtures:Account[] = [
  {id:'demo-alpha',label:'Gold strategy',broker:'Example broker',masked_login:'•••1042',environment:'demo',status:'ready'},
  {id:'demo-beta',label:'Secondary account',broker:'Example broker',masked_login:'•••2087',environment:'demo',status:'paused'},
];
export const trades = [
  {id:'SG-104',account:'demo-alpha',symbol:'XAUUSD',side:'BUY',opened:'Oct 30 · 14:32',result:24.6,status:'Closed',reason:'TP1 filled · remaining allocation closed by instruction'},
  {id:'SG-103',account:'demo-alpha',symbol:'XAUUSD',side:'SELL',opened:'Oct 30 · 11:08',result:-12.4,status:'Closed',reason:'Stop loss filled'},
  {id:'SG-102',account:'demo-beta',symbol:'XAUUSD',side:'BUY',opened:'Oct 29 · 16:10',result:18.2,status:'Closed',reason:'Both targets filled'},
];
