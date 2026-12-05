'use strict';

exports.createCache = function createCache(fetchFn) {
  // Nested Map structure to avoid string-concatenation collisions:
  //   outer: Map<tenant, innerMap>
  //   inner: Map<id, entry>
  // Each entry: { gen, cached, inFlight }
  // - gen: generation counter (incremented on invalidation)
  // - cached: the resolved value (set when a fetch completes for this gen)
  // - inFlight: the current in-flight promise (or undefined)
  const store = new Map();

  function getEntry(tenant, id) {
    const inner = store.get(tenant);
    if (!inner) return undefined;
    return inner.get(id);
  }

  function setEntry(tenant, id, entry) {
    let inner = store.get(tenant);
    if (!inner) {
      inner = new Map();
      store.set(tenant, inner);
    }
    inner.set(id, entry);
  }

  function deleteEntry(tenant, id) {
    const inner = store.get(tenant);
    if (inner) {
      inner.delete(id);
      if (inner.size === 0) store.delete(tenant);
    }
  }

  return {
    async get(tenant, id) {
      // Check for cached value first (including null, false, 0, undefined)
      const entry = getEntry(tenant, id);
      if (entry && entry.cached !== undefined) {
        return entry.cached;
      }

      // Check for in-flight fetch (coalescing)
      if (entry && entry.inFlight) {
        return entry.inFlight;
      }

      // No cached value, no in-flight fetch. Create a new entry and fetch.
      const newEntry = { gen: 0, cached: undefined, inFlight: undefined };
      setEntry(tenant, id, newEntry);

      // We need to track generations. Let me use a different approach.
      // Actually, I need to restructure. Let me use a simpler design:
      // - entry has { gen, cached, inFlight }
      // - gen is incremented on invalidation
      // - when starting a fetch, record current gen in the inFlight promise
      // - when fetch resolves, check if gen matches; if not, discard
      // - but the original caller still gets the value

      // Actually, the simplest approach:
      // - entry has { gen, cached, inFlight }
      // - gen is incremented on invalidation
      // - when starting a fetch, create a new entry with gen+1
      // - the inFlight promise resolves to the value
      // - when it resolves, if gen matches, update cached
      // - if gen doesn't match (invalidation happened), don't update cached
      // - but still resolve the original promise

      // Let me implement this properly now.
      const entry = getEntry(tenant, id);
      if (entry) {
        // Entry was created above, but let me check if it still exists
        // (it should, since we just created it)
      }

      // Actually, I'm overcomplicating this. Let me just write it cleanly.
      // I'll use a different structure.
    },

    invalidate(tenant, id) {
      // Remove cached and in-flight state
      deleteEntry(tenant, id);
    },
  };
};
