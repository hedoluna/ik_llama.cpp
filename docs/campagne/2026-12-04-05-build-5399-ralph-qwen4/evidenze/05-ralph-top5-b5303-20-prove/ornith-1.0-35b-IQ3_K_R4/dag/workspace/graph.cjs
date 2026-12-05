exports.topologicalOrder = (nodes, edges) => {
  if (!edges || edges.length === 0) {
    return nodes.slice();
  }

  // Build set of known nodes for validation
  const nodeSet = new Set(nodes);

  // Deduplicate edges and validate endpoints
  const seen = new Set();
  const uniqueEdges = [];
  for (const [prereq, dep] of edges) {
    if (!nodeSet.has(prereq) || !nodeSet.has(dep)) {
      throw new Error('UNKNOWN_NODE');
    }
    const key = `${prereq}->${dep}`;
    if (!seen.has(key)) {
      seen.add(key);
      uniqueEdges.push([prereq, dep]);
    }
  }

  // Build adjacency and in-degree
  const inDegree = new Map();
  const adj = new Map();
  for (const n of nodes) {
    inDegree.set(n, 0);
    adj.set(n, []);
  }

  for (const [prereq, dep] of uniqueEdges) {
    adj.get(prereq).push(dep);
    inDegree.set(dep, inDegree.get(dep) + 1);
  }

  // Kahn's algorithm: at each step pick the available node that appears earliest in original nodes array
  const result = [];
  const nodesIndex = new Map();
  nodes.forEach((n, i) => nodesIndex.set(n, i));

  // Collect initial available nodes (in-degree 0), sorted by original position
  const available = [];
  for (const n of nodes) {
    if (inDegree.get(n) === 0) {
      available.push(n);
    }
  }
  // available is already in original order since we iterate nodes in order

  while (available.length > 0) {
    // Pick the one earliest in original nodes array
    available.sort((a, b) => nodesIndex.get(a) - nodesIndex.get(b));
    const node = available.shift();
    result.push(node);

    for (const dep of adj.get(node)) {
      const newDeg = inDegree.get(dep) - 1;
      inDegree.set(dep, newDeg);
      if (newDeg === 0) {
        available.push(dep);
      }
    }
  }

  if (result.length !== nodes.length) {
    throw new Error('CYCLE');
  }

  return result;
};
