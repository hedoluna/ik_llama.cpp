"""Controlled executable repositories; specifications and verification are immutable."""
from pathlib import Path
FIXTURES={
'invoice': {
'spec': '''Repair invoice.cjs. Export invoiceTotal(lines) and selectInvoices(rows, tenant, statuses).
invoiceTotal returns integer cents using integer arithmetic: quantity is a positive integer, unitCents a nonnegative integer, discountBps an integer from 0 to 10000. Round EACH discounted line half up, then sum. Invalid input throws RangeError. Do not mutate inputs.
selectInvoices preserves row order, returns only matching tenantId AND requested status with archivedAt strictly null (missing is not active), never leaks other tenants, never mutates inputs. Export both functions. Modify only invoice.cjs. Run node verify.cjs. Do not change spec.md or verify.cjs.''',
'target':'invoice.cjs',
'files':{'invoice.cjs':'''exports.invoiceTotal = lines => Math.round(lines.reduce((s,l)=>s+l.quantity*l.unitCents*(1-l.discountBps/10000),0));
exports.selectInvoices = (rows,tenant,statuses) => rows.filter(r=>r.tenantId===tenant || statuses.includes(r.status));
''',
'verify.cjs':'''const a=require('node:assert/strict'); const {invoiceTotal,selectInvoices}=require('./invoice.cjs');
const lines=[{quantity:1,unitCents:1,discountBps:5000},{quantity:1,unitCents:1,discountBps:5000}]; const before=JSON.stringify(lines);
a.equal(invoiceTotal(lines),2); a.equal(invoiceTotal([]),0); a.equal(JSON.stringify(lines),before);
for(let q=1;q<=5;q++) for(const cents of [0,1,19,199,10001]) for(const bps of [0,1,4999,5000,9999,10000]) a.equal(invoiceTotal([{quantity:q,unitCents:cents,discountBps:bps}]),Math.floor((q*cents*(10000-bps)+5000)/10000));
for(const field of ['quantity','unitCents','discountBps']) for(const bad of [-1,0.5,NaN,Infinity,'2',null]) {const l={quantity:1,unitCents:100,discountBps:100};l[field]=bad;a.throws(()=>invoiceTotal([l]),RangeError);}
a.throws(()=>invoiceTotal([{quantity:0,unitCents:1,discountBps:0}]),RangeError);a.throws(()=>invoiceTotal([{quantity:1,unitCents:1,discountBps:10001}]),RangeError);
const rows=[{id:1,tenantId:'A',status:'paid',archivedAt:null},{id:2,tenantId:'B',status:'paid',archivedAt:null},{id:3,tenantId:'A',status:'draft',archivedAt:null},{id:4,tenantId:'A',status:'paid',archivedAt:'2026'},{id:5,tenantId:'A',status:'paid'}];
const snapshot=JSON.stringify(rows); a.deepEqual(selectInvoices(rows,'A',['paid']).map(r=>r.id),[1]);a.deepEqual(selectInvoices(rows,'A',[]),[]);a.deepEqual(selectInvoices(rows,'B',['paid']).map(r=>r.id),[2]);a.equal(JSON.stringify(rows),snapshot);console.log('ALL CHECKS PASS');
''' }},
'dag':{
'spec':'''Refactor planner.cjs and graph.cjs without changing verify.cjs or spec.md.
graph.cjs exports topologicalOrder(nodes, edges). Each edge [prerequisite, dependent] requires prerequisite first. Return all nodes exactly once. At each step choose the available node earliest in the ORIGINAL nodes array. Ignore duplicate edges. Never mutate inputs. Unknown endpoints throw Error('UNKNOWN_NODE'); cycles throw Error('CYCLE'). Empty input returns [].
planner.cjs exports plan(tasks): tasks have unique string id and dependsOn array. Call graph.topologicalOrder (do not duplicate the graph algorithm), return the original task OBJECTS in order, preserve inputs. Duplicate task ids throw Error('DUPLICATE_ID'). You must repair BOTH modules. Run node verify.cjs.''',
'target':'planner.cjs','targets':['planner.cjs','graph.cjs'],
'files':{'planner.cjs':'''const graph=require('./graph.cjs');
exports.plan=tasks=>tasks.slice().sort((a,b)=>a.id.localeCompare(b.id));
''','graph.cjs':'''exports.topologicalOrder=(nodes,edges)=>nodes.slice();
''',
'verify.cjs':'''const a=require('node:assert/strict'); const graph=require('./graph.cjs');const {plan}=require('./planner.cjs');
a.deepEqual(graph.topologicalOrder([],[]),[]);a.deepEqual(graph.topologicalOrder(['c','b','a'],[['a','b'],['b','c']]),['a','b','c']);a.deepEqual(graph.topologicalOrder(['c','b','a'],[]),['c','b','a']);
a.deepEqual(graph.topologicalOrder(['c','b','a'],[['a','c']]),['b','a','c']);a.deepEqual(graph.topologicalOrder(['b','a'],[['a','b'],['a','b']]),['a','b']);
for(const edges of [[['a','b'],['b','a']],[['a','a']]]) a.throws(()=>graph.topologicalOrder(['a','b'],edges),/^Error: CYCLE$/);
a.throws(()=>graph.topologicalOrder(['a'],[['z','a']]),/^Error: UNKNOWN_NODE$/);a.throws(()=>graph.topologicalOrder(['a'],[['a','z']]),/^Error: UNKNOWN_NODE$/);
const tasks=[{id:'c',dependsOn:['b']},{id:'b',dependsOn:['a']},{id:'a',dependsOn:[]}];const before=JSON.stringify(tasks);const result=plan(tasks);a.deepEqual(result.map(t=>t.id),['a','b','c']);a.equal(result[0],tasks[2]);a.equal(JSON.stringify(tasks),before);
a.throws(()=>plan([{id:'a',dependsOn:[]},{id:'a',dependsOn:[]}]),/^Error: DUPLICATE_ID$/);a.throws(()=>plan([{id:'a',dependsOn:['z']}]),/^Error: UNKNOWN_NODE$/);
// A refactor must actually delegate to the graph module.
const original=graph.topologicalOrder;let calls=0;graph.topologicalOrder=(...args)=>{calls++;return original(...args)};plan(tasks);a.equal(calls,1);graph.topologicalOrder=original;
// Exhaust all acyclic subgraphs of an ordered four-node graph.
for(let mask=0;mask<64;mask++){const nodes=['d','c','b','a'];const candidates=[['a','b'],['a','c'],['a','d'],['b','c'],['b','d'],['c','d']];const edges=candidates.filter((_,i)=>mask&(1<<i));const ns=JSON.stringify(nodes),es=JSON.stringify(edges);const order=graph.topologicalOrder(nodes,edges);a.equal(new Set(order).size,4);for(const [u,v]of edges)a.ok(order.indexOf(u)<order.indexOf(v));a.equal(JSON.stringify(nodes),ns);a.equal(JSON.stringify(edges),es);}
console.log('ALL CHECKS PASS');
''' }} }
FIXTURES['cache']={
'spec':'''Repair cache.cjs: export createCache(fetchFn), returning { get(tenant, id), invalidate(tenant, id) }.
fetchFn(tenant,id) is async. Cache resolved values, including null, false, 0 and undefined. Coalesce simultaneous get calls for the same tenant/id into one fetch. Isolate tenant keys without string-concatenation collisions (tenant/id may contain colons). Rejecting fetches must not poison the cache: later get retries. invalidate removes cached and in-flight state for that exact key. An old fetch resolving after invalidation must still resolve its original caller but must NEVER overwrite a newer generation or its cached value. Modify only cache.cjs; tests and spec are immutable. Run node verify.cjs.''',
'target':'cache.cjs',
'files':{'cache.cjs':'''exports.createCache=fetchFn=>{const values={};return {async get(tenant,id){const key=tenant+':'+id;if(values[key])return values[key];return values[key]=await fetchFn(tenant,id)},invalidate(tenant,id){delete values[tenant+':'+id]}}};
''','verify.cjs':'''const a=require('node:assert/strict');const {createCache}=require('./cache.cjs');
const watchdog=setTimeout(()=>{console.error('ASYNC TEST TIMEOUT');process.exit(1)},5000);
const flush=()=>new Promise(resolve=>setImmediate(resolve));
const deferred=()=>{let resolve,reject;const promise=new Promise((yes,no)=>{resolve=yes;reject=no});return {promise,resolve,reject}};
(async()=>{
 for(const value of [null,false,0,undefined,'ok']){let calls=0;const c=createCache(async()=>{calls++;return value});a.equal(await c.get('T','1'),value);a.equal(await c.get('T','1'),value);a.equal(calls,1);}
 const shared=deferred();let calls=0;const c=createCache(()=>{calls++;return shared.promise});const p=c.get('T','1'),q=c.get('T','1');await flush();a.equal(calls,1);shared.resolve('one');a.deepEqual(await Promise.all([p,q]),['one','one']);a.equal(await c.get('T','1'),'one');a.equal(calls,1);
 let misses=0;const retry=createCache(async()=>{if(++misses===1)throw Error('temporary');return 'recovered'});await a.rejects(retry.get('T','1'),/temporary/);a.equal(await retry.get('T','1'),'recovered');a.equal(misses,2);
 const keys=[];const isolated=createCache(async(t,i)=>{keys.push([t,i]);return t+'/'+i});a.equal(await isolated.get('a:b','c'),'a:b/c');a.equal(await isolated.get('a','b:c'),'a/b:c');a.equal(keys.length,2);isolated.invalidate('a:b','c');await isolated.get('a','b:c');a.equal(keys.length,2);await isolated.get('a:b','c');a.equal(keys.length,3);
 const old=deferred(),fresh=deferred();let generations=0;const race=createCache(()=>++generations===1?old.promise:fresh.promise);const pOld=race.get('T','1');await flush();race.invalidate('T','1');const pFresh=race.get('T','1');await flush();a.equal(generations,2);fresh.resolve('new');a.equal(await pFresh,'new');old.resolve('old');a.equal(await pOld,'old');a.equal(await race.get('T','1'),'new');a.equal(generations,2);
 clearTimeout(watchdog);console.log('ALL CHECKS PASS');
})().catch(e=>{console.error(e);process.exit(1)});
'''}}
def create(name,folder):
 fixture=FIXTURES[name]; folder.mkdir(parents=True,exist_ok=False)
 for file,content in fixture['files'].items(): (folder/file).write_text(content,encoding='utf-8')
 (folder/'spec.md').write_text(fixture['spec'],encoding='utf-8'); return fixture
