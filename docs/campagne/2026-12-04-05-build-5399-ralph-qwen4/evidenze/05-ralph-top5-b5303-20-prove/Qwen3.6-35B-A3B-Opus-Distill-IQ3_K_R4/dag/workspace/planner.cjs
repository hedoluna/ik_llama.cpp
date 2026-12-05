const graph = require('./graph.cjs');

exports.plan = (tasks) => {
  if (!tasks || tasks.length === 0) return [];

  const idSet = new Set();
  for (const task of tasks) {
    if (idSet.has(task.id)) {
      throw new Error('DUPLICATE_ID');
    }
    idSet.add(task.id);
  }

  const nodeIds = tasks.map(t => t.id);
  const edgeList = [];
  for (const task of tasks) {
    for (const dep of task.dependsOn) {
      edgeList.push([dep, task.id]);
    }
  }

  const orderedIds = graph.topologicalOrder(nodeIds, edgeList);

  const idToTask = new Map();
  for (const task of tasks) {
    idToTask.set(task.id, task);
  }

  const result = [];
  for (const id of orderedIds) {
    result.push(idToTask.get(id));
  }

  return result;
};
