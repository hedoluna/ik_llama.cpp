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
    
    // Add edge to graph (prerequisite -> dependent)
    graph.get(prerequisite).push(dependent);
    
    // Increment indegree of dependent
    indegree.set(dependent, indegree.get(dependent) + 1);
  }
  
  // Find all nodes with no prerequisites (indegree 0)
  const available = [];
  for (const node of nodes) {
    if (indegree.get(node) === 0) {
      available.push(node);
    }
  }
  
  // Sort available nodes by their original position in the nodes array
  available.sort((a, b) => nodes.indexOf(a) - nodes.indexOf(b));
  
  const result = [];
  const queue = [...available];
  
  while (queue.length > 0) {
    // Take the available node earliest in the ORIGINAL nodes array
    const node = queue.shift();
    result.push(node);
    
    // Reduce indegree of all neighbors
    for (const neighbor of graph.get(node)) {
      indegree.set(neighbor, indegree.get(neighbor) - 1);
      
      // If neighbor now has no prerequisites, add it to available
      if (indegree.get(neighbor) === 0) {
        queue.push(neighbor);
      }
    }
    
    // Re-sort available nodes by their original position in the nodes array
    queue.sort((a, b) => nodes.indexOf(a) - nodes.indexOf(b));
  }
  
  // Check for cycles
  if (result.length !== nodes.length) {
    throw new Error('CYCLE');
  }
  
  return result;
};