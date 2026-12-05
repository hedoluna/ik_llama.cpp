exports.createCache = (fetchFn) => {
  const values = {};
  const pending = {};

  return {
    async get(tenant, id) {
      const key = tenant + ':' + id;

      if (values[key] !== undefined) {
        return values[key];
      }

      if (pending[key]) {
        return pending[key];
      }

      pending[key] = fetchFn(tenant, id).then(
        (result) => {
          delete pending[key];
          values[key] = result;
          return result;
        },
        (error) => {
          delete pending[key];
          throw error;
        }
      );

      return pending[key];
    },

    invalidate(tenant, id) {
      const key = tenant + ':' + id;
      delete values[key];
      delete pending[key];
    }
  };
};