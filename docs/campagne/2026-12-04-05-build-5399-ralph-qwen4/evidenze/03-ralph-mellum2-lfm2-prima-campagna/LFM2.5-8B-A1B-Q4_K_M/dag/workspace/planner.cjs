const graph=require('./graph.cjs');
exports.plan=tasks=>tasks.slice().sort((a,b)=>a.id.localeCompare(b.id));
