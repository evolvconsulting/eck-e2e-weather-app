export function notFound(req, res, next) {
  const err = Object.assign(
    new Error(`Route not found: ${req.method} ${req.path}`),
    { status: 404, instance: req.path },
  );
  next(err);
}

export function errorHandler(err, req, res, _next) {
  const status = err.status || 500;
  const typeMap = {
    400: ["/problems/bad-request", "Bad Request"],
    404: ["/problems/resource-not-found", "City not found"],
  };
  const [type, title] = typeMap[status] ?? [
    "/problems/internal-error",
    "Internal Server Error",
  ];
  res
    .status(status)
    .type("application/problem+json")
    .json({
      type,
      title,
      status,
      detail: err.message || title,
      instance: err.instance ?? req.path,
    });
}
