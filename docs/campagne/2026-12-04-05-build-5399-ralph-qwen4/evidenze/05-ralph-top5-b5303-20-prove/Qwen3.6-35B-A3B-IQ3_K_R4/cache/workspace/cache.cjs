exports.createCache = function (fetchFn) {
  const values = new Map();
  const inFlight = new Map();
  let generation = 0;

  const makeKey = (tenant, id) => tenant + '\x00' + id;

  return {
    async get(tenant, id) {
      const key = makeKey(tenant, id);

      // Return cached value if present
      if (values.has(key)) {
        return values.get(key);
      }

      // Coalesce: if there's an in-flight request, return its promise
      if (inFlight.has(key)) {
        return inFlight.get(key).promise;
      }

      // Capture current generation for this fetch
      const myGen = generation;

      // Create the fetch promise
      const fetchPromise = (async () => {
        try {
          const value = await fetchFn(tenant, id);
          // Only cache if generation hasn't changed (no invalidation happened)
          if (generation === myGen) {
            values.set(key, value);
          }
          return value;
        } catch (err) {
          // On rejection: do NOT cache, remove from in-flight, re-throw
          inFlight.delete(key);
          throw err;
        }
      })();

      // Register in-flight
      inFlight.set(key, { promise: fetchPromise, gen: myGen });

      // Await and return the result
      const result = await fetchPromise;

      // Clean up in-flight entry (only if still there)
      if (inFlight.has(key)) {
        inFlight.delete(key);
      }

      return result;
    },

    invalidate(tenant, id) {
      const key = makeKey(tenant, id);

      // Remove cached value
      values.delete(key);

      // Remove in-flight promise (so new get() will start a fresh fetch)
      inFlight.delete(key);

      // Increment generation so old in-flight fetches won't overwrite
      generation++;
    }
  };
};
