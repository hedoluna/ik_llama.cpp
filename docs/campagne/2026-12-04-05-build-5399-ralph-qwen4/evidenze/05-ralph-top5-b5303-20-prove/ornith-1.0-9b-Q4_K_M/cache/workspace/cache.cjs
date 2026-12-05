const BY_KEY = new Map();
const BY_TENANT = new Map();
const CACHED_VALUES = new Map();

function makeKey(tenant, id) {
  return tenant + '\0' + id;
}

function getInFlight(tenant, id) {
  const key = makeKey(tenant, id);
  return BY_KEY.get(key);
}

function setInFlight(tenant, id, promise) {
  const key = makeKey(tenant, id);
  BY_KEY.set(key, promise);
  const tenantMap = BY_TENANT.get(tenant) || new Map();
  tenantMap.set(id, promise);
  BY_TENANT.set(tenant, tenantMap);
}

function removeInFlight(tenant, id) {
  const key = makeKey(tenant, id);
  BY_KEY.delete(key);
  CACHED_VALUES.delete(key);
  const tenantMap = BY_TENANT.get(tenant);
  if (tenantMap) {
    tenantMap.delete(id);
    if (tenantMap.size === 0) BY_TENANT.delete(tenant);
  }
}

function clearTenant(tenant) {
  const tenantMap = BY_TENANT.get(tenant);
  if (tenantMap) {
    for (const id of tenantMap.keys()) {
      const key = makeKey(tenant, id);
      BY_KEY.delete(key);
      CACHED_VALUES.delete(key);
    }
    BY_TENANT.delete(tenant);
  }
}

exports.createCache = fetchFn => {
  return {
    async get(tenant, id) {
      const key = makeKey(tenant, id);
      const inFlight = getInFlight(tenant, id);
      if (inFlight) return inFlight;

      const cached = CACHED_VALUES.get(key);
      if (cached !== undefined) return cached;

      const promise = fetchFn(tenant, id).then(value => {
        CACHED_VALUES.set(key, value);
        return value;
      }).catch(err => {
        CACHED_VALUES.delete(key);
        throw err;
      });

      setInFlight(tenant, id, promise);
      return promise;
    },
    invalidate(tenant, id) {
      const key = makeKey(tenant, id);
      CACHED_VALUES.delete(key);
      removeInFlight(tenant, id);
    },
    _clearTenant(tenant) {
      CACHED_VALUES.clear();
      clearTenant(tenant);
    }
  };
};
