const a=require('node:assert/strict'); const {invoiceTotal,selectInvoices}=require('./invoice.cjs');
const lines=[{quantity:1,unitCents:1,discountBps:5000},{quantity:1,unitCents:1,discountBps:5000}]; const before=JSON.stringify(lines);
a.equal(invoiceTotal(lines),2); a.equal(invoiceTotal([]),0); a.equal(JSON.stringify(lines),before);
for(let q=1;q<=5;q++) for(const cents of [0,1,19,199,10001]) for(const bps of [0,1,4999,5000,9999,10000]) a.equal(invoiceTotal([{quantity:q,unitCents:cents,discountBps:bps}]),Math.floor((q*cents*(10000-bps)+5000)/10000));
for(const field of ['quantity','unitCents','discountBps']) for(const bad of [-1,0.5,NaN,Infinity,'2',null]) {const l={quantity:1,unitCents:100,discountBps:100};l[field]=bad;a.throws(()=>invoiceTotal([l]),RangeError);}
a.throws(()=>invoiceTotal([{quantity:0,unitCents:1,discountBps:0}]),RangeError);a.throws(()=>invoiceTotal([{quantity:1,unitCents:1,discountBps:10001}]),RangeError);
const rows=[{id:1,tenantId:'A',status:'paid',archivedAt:null},{id:2,tenantId:'B',status:'paid',archivedAt:null},{id:3,tenantId:'A',status:'draft',archivedAt:null},{id:4,tenantId:'A',status:'paid',archivedAt:'2026'},{id:5,tenantId:'A',status:'paid'}];
const snapshot=JSON.stringify(rows); a.deepEqual(selectInvoices(rows,'A',['paid']).map(r=>r.id),[1]);a.deepEqual(selectInvoices(rows,'A',[]),[]);a.deepEqual(selectInvoices(rows,'B',['paid']).map(r=>r.id),[2]);a.equal(JSON.stringify(rows),snapshot);console.log('ALL CHECKS PASS');
