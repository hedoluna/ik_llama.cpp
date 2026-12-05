const graph = require('./graph.cjs');

exports.plan = (tasks) => {
  // Validate duplicate ids
  const seen = new Set();
  for (const task of tasks) {
    if (seen.has(task.id)) {
      throw new Error('DUPLICATE_ID');
    }
    seen.add(task.id);
  }

  // Build node list and edges for the graph
  const nodeIds = tasks.map(t => t.id);
  const edges = [];
  for (const task of tasks) {
    for (const dep of task.dependsOn) {
      edges.push([dep, task.id]);
    }
  }

  // Call graph.topologicalOrder
  const orderedIds = graph.topologicalOrder(nodeIds, edges);

  // Map back to original task objects
  const idToTask = new Map();
  for (const task of tasks) {
    idToTask.set(task.id, task);
  }

  return orderedIds.map(id => idToTask.get(id));
};
