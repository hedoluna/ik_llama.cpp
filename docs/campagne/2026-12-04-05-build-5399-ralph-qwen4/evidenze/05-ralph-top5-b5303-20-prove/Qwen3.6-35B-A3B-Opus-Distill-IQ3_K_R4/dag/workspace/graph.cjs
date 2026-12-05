exports.topologicalOrder = (nodes, edges) => {
  if (!nodes || !edges) return [];
  if (nodes.length === 0) return [];

  const nodeSet = new Set(nodes);
  const inDegree = new Map();
  const adj = new Map();

  for (const node of nodes) {
    inDegree.set(node, 0);
    adj.set(node, []);
  }

  const seenEdges = new Set();
  for (const [prerequisite, dependent] of edges) {
    if (!nodeSet.has(prerequisite) || !nodeSet.has(dependent)) {
      throw new Error('UNKNOWN_NODE');
    }
    const edgeKey = `${prerequisite}->${dependent}`;
    if (seenEdges.has(edgeKey)) continue;
    seenEdges.add(edgeKey);
    adj.get(prerequisite).push(dependent);
    inDegree.set(dependent, inDegree.get(dependent) + 1);
  }

  const queue = [];
  for (const node of nodes) {
    if (inDegree.get(node) === 0) {
      queue.push(node);
    }
  }

  const result = [];
  while (queue.length > 0) {
    queue.sort((a, b) => nodes.indexOf(a) - nodes.indexOf(b));
    const node = queue.shift();
    result.push(node);
    for (const neighbor of adj.get(node)) {
      inDegree.set(neighbor, inDegree.get(neighbor) - 1);
      if (inDegree.get(neighbor) === 0) {
        queue.push(neighbor);
      }
    }
  }

  if (result.length !== nodes.length) {
    throw new Error('CYCLE');
  }

  return result;
};
