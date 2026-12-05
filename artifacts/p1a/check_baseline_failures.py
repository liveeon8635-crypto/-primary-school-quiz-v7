"""Reproduce selected failures with production Python sources loaded from main.

Read-only git loader; no checkout, DB or business source mutation. Pytest's own
conftest supplies temporary SQLite. Test files are unchanged relative to main.
"""
import importlib.abc
import importlib.util
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
base = '1b819aa5e848437a863ca31070a8722db260df16'
paths = subprocess.check_output(['git','diff','--name-only',base,'--','changying'], encoding='utf-8').splitlines()
sources = {}
for path in paths:
    if not path.endswith('.py'):
        continue
    result = subprocess.run(['git','show',base+':'+path], capture_output=True, encoding='utf-8')
    if result.returncode == 0:
        sources[path[:-3].replace('/', '.')] = (path, result.stdout)

class BaselineLoader(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, fullname, path=None, target=None):
        if fullname in sources:
            return importlib.util.spec_from_loader(fullname, self)
    def create_module(self, spec):
        return None
    def exec_module(self, module):
        path, source = sources[module.__name__]
        module.__file__ = str(root / path)
        exec(compile(source, module.__file__, 'exec'), module.__dict__)

sys.meta_path.insert(0, BaselineLoader())
if __name__ == '__main__':
    print('BASELINE_PYTHON_SOURCES=' + base, flush=True)
    print('OVERRIDDEN_MODULE_COUNT=' + str(len(sources)), flush=True)
    # The API test launches a fresh Python process; apply the same read-only
    # source loader there before its actual test script imports the app.
    original_run = subprocess.run
    loader_path = str(Path(__file__).resolve())
    def run_with_baseline(args, *positional, **kwargs):
        if isinstance(args, list) and len(args) > 2 and args[0] == sys.executable and args[1] == '-c':
            args = list(args)
            args[2] = 'import runpy;runpy.run_path(' + repr(loader_path) + ',run_name="p1a_baseline_loader");' + args[2]
        return original_run(args, *positional, **kwargs)
    subprocess.run = run_with_baseline
    import pytest
    raise SystemExit(pytest.main([
        'tests/test_battle_rules.py::test_battle_maps_tiers_and_trophy_protection',
        'tests/test_battle_api.py::test_battle_real_routes_and_student_flow',
        '-q', '--tb=short',
    ]))
