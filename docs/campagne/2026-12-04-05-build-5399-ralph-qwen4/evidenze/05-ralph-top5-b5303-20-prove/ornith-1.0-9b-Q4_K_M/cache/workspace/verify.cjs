const a=require('node:assert/strict');const {createCache}=require('./cache.cjs');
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
