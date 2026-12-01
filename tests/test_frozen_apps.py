"""Every companion app must be bundled in the frozen executable (issues #305-#307)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))

import app_modules  # noqa: E402
import build_exe  # noqa: E402
import build_program  # noqa: E402
from core import apps  # noqa: E402


class FrozenApps(unittest.TestCase):
    def test_every_launch_target_is_bundled_in_exe(self):
        for name, module in apps.MODULES.items():
            self.assertIn('core.apps.' + module, build_exe.RUNTIME_MODULES, name)
        self.assertIn('core.apps.repair', build_exe.RUNTIME_MODULES)

    def test_every_launch_target_is_bundled_in_program_build(self):
        cmd = build_program.command(Path('e.py'), 'x', Path('/tmp/w'), Path('/tmp/d'))
        for module in apps.MODULES.values():
            self.assertIn('core.apps.' + module, cmd)

    def test_every_app_file_is_listed(self):
        for path in (ROOT / 'core' / 'apps').glob('*.py'):
            if path.stem != '__init__':
                self.assertIn('core.apps.' + path.stem, app_modules.hidden_imports())

    def test_every_app_imports(self):
        import importlib
        for name in app_modules.app_modules():
            if name.endswith('.gui'):
                continue
            importlib.import_module(name)


if __name__ == '__main__':
    unittest.main()
