const topologicalOrder = (nodes, edges) => {
  if (!nodes || nodes.length === 0) return [];

  // Validate all nodes and edges
  const nodeSet = new Set(nodes);
  for (const [prereq, dep] of edges) {
    if (!nodeSet.has(prereq) || !nodeSet.has(dep)) {
      throw new Error('UNKNOWN_NODE');
    }
  }

  // Build adjacency list and in-degree count
  // Edge [prereq, dep] means prereq -> dep (prereq must come first)
  const inDegree = new Map();
  const adj = new Map();
  for (const node of nodes) {
    inDegree.set(node, 0);
    adj.set(node, []);
  }

  // Deduplicate edges
  const uniqueEdges = [];
  const seen = new Set();
  for (const [prereq, dep] of edges) {
    const key = prereq + '->' + dep;
    if (!seen.has(key)) {
      seen.add(key);
      uniqueEdges.push([prereq, dep]);
    }
  }

  for (const [prereq, dep] of uniqueEdges) {
    adj.get(prereq).push(dep);
    inDegree.set(dep, inDegree.get(dep) + 1);
  }

  // Kahn's algorithm: at each step, choose the available node earliest in the ORIGINAL nodes array
  const result = [];
  const originalOrder = nodes.slice(); // preserve original order for tie-breaking
  const available = [];

  for (const node of originalOrder) {
    if (inDegree.get(node) === 0) {
      available.push(node);
    }
  }

  while (available.length > 0) {
    // Pick the earliest in original order
    const current = available.shift();
    result.push(current);

    // Update available set
    for (const neighbor of adj.get(current)) {
      inDegree.set(neighbor, inDegree.get(neighbor) - 1);
      if (inDegree.get(neighbor) === 0) {
        available.push(neighbor);
      }
    }

    // Re-sort available by original order
    available.sort((a, b) => originalOrder.indexOf(a) - originalOrder.indexOf(b));
  }

  if (result.length !== nodes.length) {
    throw new Error('CYCLE');
  }

  return result;
};

exports.topologicalOrder = topologicalOrder;
