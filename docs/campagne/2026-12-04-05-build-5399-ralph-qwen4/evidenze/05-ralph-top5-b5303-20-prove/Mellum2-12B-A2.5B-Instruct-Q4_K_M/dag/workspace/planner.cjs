const graph = require('./graph.cjs');

exports.plan = (tasks) => {
  // Check for duplicate IDs
  const ids = tasks.map(task => task.id);
  const uniqueIds = new Set(ids);
  if (uniqueIds.size !== ids.length) {
    throw new Error('DUPLICATE_ID');
  }
  
  // Create edges from dependencies
  const edges = [];
  for (const task of tasks) {
    for (const dependency of task.dependsOn) {
      edges.push([dependency, task.id]);
    }
  }
  
  // Get all task IDs
  const nodes = tasks.map(task => task.id);
  
  // Call graph.topologicalOrder to get the order
  const order = graph.topologicalOrder(nodes, edges);
  
  // Return the original task objects in order
  const taskMap = {};
  for (const task of tasks) {
    taskMap[task.id] = task;
  }
  
  return order.map(id => taskMap[id]);
};