exports.topologicalOrder = (nodes, edges) => {
  // Create a set of nodes for quick lookup
  const nodeSet = new Set(nodes);
  
  // Build adjacency list and indegree count
  const graph = new Map();
  const indegree = new Map();
  
  // Initialize all nodes
  for (const node of nodes) {
    graph.set(node, []);
    indegree.set(node, 0);
  }
  
  // Process edges
  for (const [prerequisite, dependent] of edges) {
    // Check for unknown nodes
    if (!nodeSet.has(prerequisite)) {
      throw new Error('UNKNOWN_NODE');
    }
    if (!nodeSet.has(dependent)) {
      throw new Error('UNKNOWN_NODE');
    }
    
    // Add edge to graph
    graph.get(prerequisite).push(dependent);
    indegree.set(dependent, indegree.get(dependent) + 1);
  }
  
  // Find all nodes with no incoming edges
  const queue = [];
  for (const [node, degree] of indegree) {
    if (degree === 0) {
      queue.push(node);
    }
  }
  
  // Sort queue to always choose the earliest node in the original array
  queue.sort((a, b) => nodes.indexOf(a) - nodes.indexOf(b));
  
  const result = [];
  
  while (queue.length > 0) {
    // Take the earliest available node
    const node = queue.shift();
    result.push(node);
    
    // Remove edges from this node
    for (const dependent of graph.get(node)) {
      indegree.set(dependent, indegree.get(dependent) - 1);
      if (indegree.get(dependent) === 0) {
        queue.push(dependent);
      }
    }
    
    // Re-sort queue to maintain the order
    queue.sort((a, b) => nodes.indexOf(a) - nodes.indexOf(b));
  }
  
  // Check for cycles
  if (result.length !== nodes.length) {
    throw new Error('CYCLE');
  }
  
  return result;
};