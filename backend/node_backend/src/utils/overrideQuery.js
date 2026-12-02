// Express 5 re-parses req.query on every access, so assigning to it is silently lost.
// Alias routes use this to pin extra query parameters.
function overrideQuery(overrides) {
  return (req, res, next) => {
    Object.defineProperty(req, "query", {
      value: { ...req.query, ...overrides },
      configurable: true,
      enumerable: true,
      writable: true,
    });
    next();
  };
}

module.exports = overrideQuery;
