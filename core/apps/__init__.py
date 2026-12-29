"""APL companion apps: the Launcher, Terminal, Docs, Libraries, Examples and Benchmark.

Each one is a small program that ships inside the same executable as the
language and starts with `عمار <اسم>`. They use only the standard library.
"""


#: Apps that live in their own module: name -> module.
MODULES = {"studio": "studio", "playground": "playground", "debugger": "stepper", "packager": "packager", "learn": "learn", "projects": "projects",
           "profiler": "profiler", "formatter": "formatter", "tests": "tests_app",
           "games": "games", "store": "store", "update": "updater"}


def launch(name, argv):
    """Start a companion app by name. Returns an exit code."""
    if name == "launcher":
        from core.apps import launcher
        return launcher.run(argv)
    if name == "terminal":
        from core.apps import terminal
        return terminal.run(argv)
    if name == "docs":
        from core.apps import docs
        return docs.run(argv)
    if name == "libraries":
        from core.apps import docs
        return docs.run(argv, libraries=True)
    if name == "examples":
        from core.apps import examples
        return examples.run(argv)
    if name == "benchmark":
        from core.apps import bench
        return bench.run(argv)
    if name == "repair":
        from core.apps import repair
        return repair.run(argv)
    if name in MODULES:
        import importlib
        return importlib.import_module("core.apps." + MODULES[name]).run(argv)
    raise ValueError(name)
