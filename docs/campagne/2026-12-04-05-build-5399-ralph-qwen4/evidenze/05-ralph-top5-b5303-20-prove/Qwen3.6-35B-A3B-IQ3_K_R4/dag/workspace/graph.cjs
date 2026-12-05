exports.topologicalOrder = (nodes, edges) => {
  if (!nodes || nodes.length === 0) return [];

  // Validate all nodes in edges exist
  const nodeSet = new Set(nodes);
  for (const [from, to] of edges) {
    if (!nodeSet.has(from) || !nodeSet.has(to)) {
      throw new Error('UNKNOWN_NODE');
    }
  }

  // Build adjacency list and in-degree count, ignoring duplicate edges
  const inDegree = new Map();
  const adj = new Map();
  for (const n of nodes) {
    inDegree.set(n, 0);
    adj.set(n, new Set());
  }

  for (const [from, to] of edges) {
    if (!adj.get(from).has(to)) {
      adj.get(from).add(to);
      inDegree.set(to, inDegree.get(to) + 1);
    }
  }

  // Build ordered list of nodes for tie-breaking (earliest in original array)
  const nodeOrder = nodes.slice(); // preserve original order

  // Kahn's algorithm with tie-breaking by original array position
  const result = [];
  const available = [];

  // Find all nodes with in-degree 0, sorted by their position in nodeOrder
  for (const n of nodeOrder) {
    if (inDegree.get(n) === 0) {
      available.push(n);
    }
  }

  while (available.length > 0) {
    // Pick the available node earliest in the original nodes array
    available.sort((a, b) => nodeOrder.indexOf(a) - nodeOrder.indexOf(b));
    const current = available.shift();
    result.push(current);

    for (const neighbor of adj.get(current)) {
      inDegree.set(neighbor, inDegree.get(neighbor) - 1);
      if (inDegree.get(neighbor) === 0) {
        available.push(neighbor);
      }
    }
  }

  if (result.length !== nodes.length) {
    throw new Error('CYCLE');
  }

  return result;
};
