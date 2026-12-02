#!/usr/bin/env python3
"""Migration catalog and upgrade-fixture consistency checks."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = sorted((ROOT / 'apps/gateway/migrations').glob('*.sql'))
versions = [int(path.name[:3]) for path in MIGRATIONS]
errors = []
if not MIGRATIONS or versions != list(range(1, len(MIGRATIONS) + 1)):
    errors.append(f'migration sequence is not contiguous: {versions}')
for version, path in zip(versions, MIGRATIONS):
    text = path.read_text()
    if not re.search(rf'INSERT INTO schema_migrations\(version\) VALUES \({version}\);', text):
        errors.append(f'{path} does not record schema version {version}')
    if len(re.findall(r'INSERT INTO schema_migrations', text)) != 1:
        errors.append(f'{path} records schema_migrations more than once')

upgrade = (ROOT / 'tests/e2e/check_upgrade.py').read_text()
if "LATEST_SCHEMA = max(int(path.name[:3]) for path in MIGRATIONS)" not in upgrade:
    errors.append('check_upgrade.py does not derive the latest schema from the migration catalog')
for historical in (14, 16):
    if historical >= len(MIGRATIONS):
        errors.append(f'historical schema {historical} has no migration')
if errors:
    print('\n'.join(errors), file=sys.stderr)
    sys.exit(1)
print(f'Migration catalog: {len(MIGRATIONS)} migrations, latest schema {versions[-1]}')
