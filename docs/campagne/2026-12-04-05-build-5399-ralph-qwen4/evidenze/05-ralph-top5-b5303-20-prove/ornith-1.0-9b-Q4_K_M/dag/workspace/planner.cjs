const graph = require('./graph.cjs');

const plan = tasks => {
  // Check for duplicate task ids
  const ids = tasks.map(t => t.id);
  const uniqueIds = new Set(ids);
  if (ids.length !== uniqueIds.size) {
    throw new Error('DUPLICATE_ID');
  }

  // Build edges: for each task, each dependency is [dependency, task]
  const edges = [];
  for (const task of tasks) {
    for (const dep of task.dependsOn) {
      edges.push([dep, task.id]);
    }
  }

  // Call graph.topologicalOrder with node ids
  const order = graph.topologicalOrder(ids, edges);

  // Return original task objects in order
  return order.map(id => tasks.find(t => t.id === id));
};

exports.plan = plan;
