import importlib, inspect, types
def resolve(path):
    parts = path.split(".")
    for cut in range(len(parts), 0, -1):
        try:
            obj = importlib.import_module(".".join(parts[:cut]))
# attribute walk, a missing attribute is expected
        except Exception:  # nosec B112
            continue
        chain = [obj]
        try:
            for p in parts[cut:]:
                obj = getattr(obj, p)
                chain.append(obj)
# attribute walk, a missing attribute is expected
        except Exception:  # nosec B112
            continue
        return chain, parts[cut:]
    return None


def canonical(path):
    """مفتاح الهوية الحقيقية للكائن، أو None لو غير قابل للحل/غير مناسب للمقارنة."""
    if not path or path.startswith("@"):
        return None
    r = resolve(path)
    if r is None:
        return None
    chain, rest = r
    obj = chain[-1]
    if rest and inspect.isclass(chain[-2]):
        owner = chain[-2]
        for k in owner.__mro__:
            if rest[-1] in k.__dict__:
                return ("member", k.__module__, k.__qualname__, rest[-1])
        return ("member", owner.__module__, owner.__qualname__, rest[-1])
    if isinstance(obj, types.ModuleType):
        return None
    if (inspect.isclass(obj) or inspect.isfunction(obj) or inspect.isbuiltin(obj)
            or inspect.ismethoddescriptor(obj)):
        mod = getattr(obj, "__module__", None)
        qn = getattr(obj, "__qualname__", getattr(obj, "__name__", None))
        if mod and qn:
            return ("object", mod, qn)
    return None
