const graph = require('./graph.cjs');

exports.plan = (tasks) => {
  // Validate unique IDs
  const ids = new Set();
  for (const t of tasks) {
    if (ids.has(t.id)) {
      throw new Error('DUPLICATE_ID');
    }
    ids.add(t.id);
  }

  // Build node list and edges from task dependencies
  const nodes = tasks.map(t => t.id);
  const edges = [];
  for (const t of tasks) {
    for (const dep of t.dependsOn) {
      edges.push([dep, t.id]);
    }
  }

  // Use graph.topologicalOrder
  const ordered = graph.topologicalOrder(nodes, edges);

  // Map back to original task objects
  const idToTask = new Map();
  for (const t of tasks) {
    idToTask.set(t.id, t);
  }

  return ordered.map(id => idToTask.get(id));
};
