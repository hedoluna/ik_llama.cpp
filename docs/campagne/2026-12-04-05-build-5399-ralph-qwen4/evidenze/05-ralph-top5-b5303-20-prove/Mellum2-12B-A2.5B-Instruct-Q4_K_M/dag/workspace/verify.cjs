const a=require('node:assert/strict'); const graph=require('./graph.cjs');const {plan}=require('./planner.cjs');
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
