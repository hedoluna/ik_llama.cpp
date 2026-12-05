const graph=require('./graph.cjs');

exports.plan=tasks => {
  // Check for duplicate task IDs
  const ids = tasks.map(task => task.id);
  const uniqueIds = new Set(ids);
  if (uniqueIds.size !== ids.length) {
    throw new Error('DUPLICATE_ID');
  }
  
  // Call graph.topologicalOrder to get the order of task IDs
  const taskIds = graph.topologicalOrder(
    tasks.map(task => task.id),
    tasks.map(task => 
      task.dependsOn.map(dep => [dep, task.id])
    ).reduce((acc, curr) => {
      if (acc.length === 0) return curr;
      return acc.concat(curr);
    }, [])
  );
  
  // Return the original task objects in order
  const taskMap = new Map();
  for (const task of tasks) {
    taskMap.set(task.id, task);
  }
  
  return taskIds.map(id => taskMap.get(id));
};