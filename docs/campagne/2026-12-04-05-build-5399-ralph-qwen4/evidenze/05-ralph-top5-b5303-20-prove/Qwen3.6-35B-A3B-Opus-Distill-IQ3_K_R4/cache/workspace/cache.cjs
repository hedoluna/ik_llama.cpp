exports.createCache = function (fetchFn) {
  const cache = new Map();
  let generation = 0;

  function makeKey(tenant, id) {
    // Use a delimiter that won't appear in tenant/id to avoid collisions
    // Since tenant/id may contain colons, use a different separator
    return `${tenant}\x00${id}`;
  }

  function invalidate(tenant, id) {
    const key = makeKey(tenant, id);
    cache.delete(key);
    generation++;
  }

  async function get(tenant, id) {
    const key = makeKey(tenant, id);
    const currentGen = generation;

    // Check if we have a cached value for this generation
    const cached = cache.get(key);
    if (cached && cached.generation === currentGen) {
      return cached.value;
    }

    // Check if there's an in-flight request for this key
    if (cached && cached.inFlight) {
      // Wait for the in-flight request to complete
      try {
        const result = await cached.inFlight;
        // If the result is from the current generation, return it
        if (cached.generation === currentGen) {
          return result;
        }
        // If the generation changed (e.g., due to invalidation),
        // we need to fetch again
      } catch (err) {
        // If the in-flight request failed, don't cache the error
        // and retry
      }
    }

    // Create a new in-flight request
    const inFlightPromise = fetchFn(tenant, id).catch(() => {
      // If fetch fails, don't cache the error - allow retry
      // But we need to handle this carefully
    });

    // Store the in-flight promise with metadata
    const entry = {
      generation: currentGen,
      inFlight: inFlightPromise,
      value: null
    };

    // Update cache with in-flight promise
    cache.set(key, entry);

    try {
      const result = await inFlightPromise;

      // Check if this is still the current generation
      // If generation changed (invalidation happened), don't cache
      if (generation === currentGen) {
        // Cache the result (including null, false, 0, undefined)
        cache.set(key, {
          generation: currentGen,
          inFlight: null,
          value: result
        });
        return result;
      } else {
        // Generation changed - don't cache this result
        // But still return it to the caller
        return result;
      }
    } catch (err) {
      // Fetch failed - don't cache the error
      // Remove the in-flight entry so retry can happen
      const currentEntry = cache.get(key);
      if (currentEntry && currentEntry.generation === currentGen) {
        cache.delete(key);
      }
      throw err;
    }
  }

  return { get, invalidate };
};
