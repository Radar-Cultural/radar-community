#!/usr/bin/env python3
"""Plan or explicitly activate one verified Radar candidate; never restore/drop a DB."""

import argparse
import fcntl
import hashlib
import http.client
import json
import os
import pwd
import re
import shlex
import shutil
import signal
import stat
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

from verify_existing_rows import capture, compare
from verify_snapshot import verify_snapshot

ROOT = Path('/opt/radar-community')
STATE = Path('/var/lib/radar-community')
ENV_ROOT = Path('/etc/radar-community')
WEB_ROOT = Path('/var/www')
SYSTEMD_ROOT = Path('/etc/systemd/system')
PG_BIN = Path('/usr/lib/postgresql/17/bin')
PG_PORT = 55433
INSTANCES = (
    ('production', 'radar-prod', 'radar_community_prod', 'radarcultural.mx', 8210, 8093),
    ('test', 'radar-test', 'radar_community_test', 'test.radarcultural.mx', 8211, 8095),
)
FLAGS = (
    'PUBLIC_ACCOUNTS_ENABLED',
    'COMMUNITY_CONTRIBUTIONS_ENABLED',
    'SITE_INTEGRATIONS_ENABLED',
    'COMMUNITY_PROPOSALS_ENABLED',
    'HARVESTING_ENABLED',
)
RUNTIME_FLAGS = FLAGS + (
    'ORGANIZATION_REQUESTS_ENABLED',
    'WEB_PUSH_ENABLED',
    'TRANSACTIONAL_EMAIL_ENABLED',
    'ACCOUNT_SECURITY_ENABLED',
    'RADAR_INSTITUTIONAL_ENABLED',
)
TEST_TIMERS = frozenset(
    'radar-community-' + suffix + '-test.timer'
    for suffix in ('clean', 'luna-sync', 'reminders', 'organization-requests')
)
TIMERS = (
    frozenset(
        'radar-community-' + suffix + '.timer'
        for suffix in ('backup', 'clean-production', 'clean-test', 'health', 'heartbeat')
    )
    | TEST_TIMERS
)
SAFE_OPERATIONS = frozenset(
    (
        'CreateModel',
        'AddField',
        'AddIndex',
        'AddConstraint',
        'AlterModelOptions',
        'AlterModelManagers',
    )
)
# These operations were reviewed as adding new records/columns or relaxing a legacy FK.
# Their exact bytes remain covered by the artifact and explicit migration-plan hash.
REVIEWED_SPECIAL = {
    ('accounts', '0005_alter_organizationprofile_user_organizationaudit_and_more'): {
        'AlterField',
        'RunPython',
    },
    ('catalog', '0005_externalidentity_identitydecision_and_more'): {'RunPython'},
    ('events', '0008_event_publisher'): {'RunPython'},
}
CAPABILITIES = (
    'registration_enabled',
    'contributions_enabled',
    'site_integrations_enabled',
    'proposals_enabled',
)
CAPABILITY_FLAGS = {
    'registration_enabled': 'PUBLIC_ACCOUNTS_ENABLED',
    'contributions_enabled': 'COMMUNITY_CONTRIBUTIONS_ENABLED',
    'site_integrations_enabled': 'SITE_INTEGRATIONS_ENABLED',
    'proposals_enabled': 'COMMUNITY_PROPOSALS_ENABLED',
}


class ActivationError(Exception):
    pass


def release_id(value):
    if not re.fullmatch(r'20[0-9]{6}-[a-z0-9-]{1,60}', value):
        raise ActivationError('Invalid release identifier')
    return value


def file_hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def regular(path, *, private=False):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ActivationError('Expected an unlinked regular file')
    if private and (info.st_uid != 0 or stat.S_IMODE(info.st_mode) & 0o027):
        raise ActivationError('Environment must be root-owned and private')
    return info


def environment_flags(values):
    flags = {}
    for key in RUNTIME_FLAGS:
        value = values.get(key, 'false').casefold()
        if value not in {'true', '1', 'yes', 'on', 'false', '0', 'no', 'off'}:
            raise ActivationError('Invalid boolean feature flag')
        flags[key] = value in {'true', '1', 'yes', 'on'}
    return flags


def read_environment(path, *, preserve_flags=False, expected_sha256=None):
    regular(path, private=True)
    raw = path.read_bytes()
    if preserve_flags and (
        not expected_sha256
        or not re.fullmatch(r'[0-9a-f]{64}', expected_sha256)
        or hashlib.sha256(raw).hexdigest() != expected_sha256
    ):
        raise ActivationError('Protected TEST environment differs from the inspected hash')
    values = {}
    for line in raw.decode('utf-8').splitlines():
        if not line.strip() or line.lstrip().startswith(('#', ';')):
            continue
        if '=' not in line:
            raise ActivationError('Unsupported environment syntax')
        key, encoded = line.split('=', 1)
        key = key.strip()
        if not re.fullmatch(r'[A-Z_][A-Z0-9_]*', key) or key in values:
            raise ActivationError('Ambiguous environment key')
        parts = shlex.split(encoded, comments=False, posix=True)
        if len(parts) > 1 or '\x00' in encoded:
            raise ActivationError('Unsupported environment value')
        values[key] = parts[0] if parts else ''
    if values.get('DEBUG', 'false').casefold() not in {'false', '0', 'no', 'off'}:
        raise ActivationError('DEBUG must remain disabled')
    flags = environment_flags(values)
    if flags['RADAR_INSTITUTIONAL_ENABLED']:
        raise ActivationError('The private institutional module is outside this release scope')
    if not preserve_flags and any(flags.values()):
        raise ActivationError('Public/legal flags must remain disabled')
    try:
        dsn = urlsplit(values['DATABASE_URL'])
        if (
            dsn.scheme not in {'postgres', 'postgresql'}
            or dsn.hostname not in {'127.0.0.1', 'localhost', '::1'}
            or dsn.port != PG_PORT
        ):
            raise ActivationError('Only the dedicated Radar cluster is allowed')
        database = unquote(dsn.path.removeprefix('/'))
    except (KeyError, ValueError) as error:
        raise ActivationError('Invalid protected database configuration') from error
    return raw, values, database


def replace_static_root(raw, destination):
    lines, found = [], False
    for line in raw.decode('utf-8').splitlines(keepends=True):
        if re.match(r'^\s*DJANGO_STATIC_ROOT\s*=', line):
            ending = '\r\n' if line.endswith('\r\n') else '\n'
            lines.append('DJANGO_STATIC_ROOT=' + str(destination) + ending)
            found = True
        else:
            lines.append(line)
    if not found:
        if lines and not lines[-1].endswith('\n'):
            lines[-1] += '\n'
        lines.append('DJANGO_STATIC_ROOT=' + str(destination) + '\n')
    return ''.join(lines).encode('utf-8')


def atomic_environment(path, content, metadata):
    """Change content on the same filesystem, preserving ownership, mode and xattrs."""
    fd, temporary = tempfile.mkstemp(prefix='.radar-env-', dir=path.parent)
    temporary = Path(temporary)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fchown(stream.fileno(), metadata.st_uid, metadata.st_gid)
            os.fchmod(stream.fileno(), stat.S_IMODE(metadata.st_mode))
            for name in os.listxattr(path, follow_symlinks=False):
                os.setxattr(temporary, name, os.getxattr(path, name, follow_symlinks=False))
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)


def atomic_link(path, target):
    temporary = path.parent / ('.radar-link-' + str(os.getpid()))
    if temporary.exists() or temporary.is_symlink():
        raise ActivationError('Temporary link already exists')
    try:
        temporary.symlink_to(target)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def atomic_new_file(path, content):
    fd, temporary = tempfile.mkstemp(prefix='.radar-unit-', dir=path.parent)
    temporary = Path(temporary)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fchmod(stream.fileno(), 0o644)
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def test_unit_command(value, expected_link, isolated_link):
    match = re.search(r'argv\[\]=(.*?)\s+;\s+ignore_errors=', value)
    if match is None:
        raise ActivationError('Unrecognized systemd ExecStart encoding')
    arguments = shlex.split(match.group(1))
    if (
        not arguments
        or arguments[0] != str(expected_link / 'venv/bin/gunicorn')
        or any(not re.fullmatch(r'[A-Za-z0-9_./:=,+@-]+', value) for value in arguments)
    ):
        raise ActivationError('Unreviewed test gunicorn invocation')

    def option(*names):
        values = []
        for index, token in enumerate(arguments):
            for name in names:
                if token == name and index + 1 < len(arguments):
                    values.append(arguments[index + 1])
                elif token.startswith(name + '='):
                    values.append(token[len(name) + 1 :])
        return values

    if (
        option('--bind', '-b') != ['127.0.0.1:8211']
        or option('--workers', '-w') != ['1']
        or option('--threads') != ['2']
    ):
        raise ActivationError('Test bind/workers/threads differ from reviewed configuration')
    arguments[0] = str(isolated_link / 'venv/bin/gunicorn')
    return ' '.join(arguments)


def safe_relative(value):
    path = Path(value)
    if (
        not value
        or value != path.as_posix()
        or path.is_absolute()
        or any(part in {'.', '..'} for part in path.parts)
    ):
        raise ActivationError('Unsafe asset path')
    return path


def contained_file(root, relative):
    relative = safe_relative(str(relative))
    if root.is_symlink() or not root.is_dir():
        raise ActivationError('Asset root must be a real directory')
    for parent in relative.parents:
        directory = root / parent
        if directory.is_symlink() or not directory.is_dir():
            raise ActivationError('Asset parent must be a real directory')
    path = root / relative
    regular(path)
    if not path.resolve(strict=True).is_relative_to(root.resolve(strict=True)):
        raise ActivationError('Asset escaped its directory')
    return path


def public_directory(path, base):
    """Create only managed directories, with traversable modes despite private umask."""
    if not path.is_relative_to(base) or any(part == '..' for part in path.parts):
        raise ActivationError('Directory is outside its managed root')
    if base.is_symlink() or not base.is_dir():
        raise ActivationError('Managed root must be a real directory')
    current = base
    for part in path.relative_to(base).parts:
        current = current / part
        if current.is_symlink():
            raise ActivationError('Managed directory symlink is forbidden')
        if not current.exists():
            current.mkdir(mode=0o755)
            current.chmod(0o755)
        if not current.is_dir():
            raise ActivationError('Managed path is not a directory')


def merge_tree(source, destination, *, collisions=True):
    """Only regular files, no overwrite of a different cached asset."""
    if source.is_symlink() or not source.is_dir():
        raise ActivationError('Asset root must be a real directory')
    for path in sorted(source.rglob('*')):
        if path.is_symlink():
            raise ActivationError('Asset symlink is forbidden')
        target = destination / path.relative_to(source)
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True, mode=0o755)
            target.chmod(0o755)
            continue
        regular(path)
        if target.is_symlink():
            raise ActivationError('Destination asset symlink is forbidden')
        if target.exists():
            regular(target)
            if collisions and file_hash(path) != file_hash(target):
                raise ActivationError('Cached asset path has different bytes')
            continue
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
        target.parent.chmod(0o755)
        shutil.copyfile(path, target)
        target.chmod(0o644)


def retain_hashed_static(source, destination):
    manifest = contained_file(source, 'staticfiles.json')
    data = json.loads(manifest.read_bytes())
    paths = data.get('paths')
    if not isinstance(paths, dict):
        raise ActivationError('Old static manifest is missing its paths')
    retained = {}
    for name in sorted(set(paths.values())):
        relative = safe_relative(name)
        if not re.search(r'\.[0-9a-f]{12}(?:\.|$)', relative.name):
            raise ActivationError('Unexpected old static hash name')
        for suffix in ('', '.gz', '.br'):
            origin = source / (str(relative) + suffix)
            if not origin.exists() and suffix:
                continue
            origin = contained_file(source, str(relative) + suffix)
            target = destination / origin.relative_to(source)
            public_directory(target.parent, destination)
            shutil.copyfile(origin, target)
            retained[str(origin.relative_to(source))] = file_hash(origin)
    return retained


def inspection_program():
    # JSON-only output, no DSN/password/secret or model rows. The session is read-only.
    return (
        """import hashlib,json,os
os.environ['DJANGO_SETTINGS_MODULE']='radar_api.settings'
import django
django.setup()
from django.conf import settings
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
with connection.cursor() as cursor:
 cursor.execute('SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY')
 cursor.execute('SELECT current_database(), inet_server_port(), '
                'pg_database_size(current_database())')
 database,port,size=cursor.fetchone()
executor=MigrationExecutor(connection)
plan=[]
for migration,backwards in executor.migration_plan(executor.loader.graph.leaf_nodes()):
 if backwards: raise RuntimeError('Backward migration is forbidden')
 plan.append({'app':migration.app_label,'name':migration.name,
              'operations':[type(op).__name__ for op in migration.operations]})
encoded=json.dumps(plan,sort_keys=True,separators=(',',':')).encode()
print(json.dumps({'database':database,'port':port,'database_bytes':size,
 'plan':plan,'plan_sha256':hashlib.sha256(encoded).hexdigest(),
 'debug':settings.DEBUG,'prefix':settings.BACKEND_PATH_PREFIX,'static_root':str(settings.STATIC_ROOT),
 'flags':{key:getattr(settings,key,False) for key in """
        + repr(RUNTIME_FLAGS)
        + """}}))
"""
    )


class Activator:
    def __init__(self, args):
        self.args = args
        self.private = None
        self.instances = []
        self.paused = []
        self.switched = False
        self.changed_links = []
        self.changed_environments = []
        self.integrity_failed = False
        self.stopped = False
        self.only_test = getattr(args, 'only_test', False)
        self.only_production = getattr(args, 'only_production', False)
        if self.only_test and self.only_production:
            raise ActivationError('Choose exactly one authorized instance')
        self.preserve_flags = getattr(args, 'preserve_existing_feature_flags', False)
        self.expected_environment_hash = getattr(args, 'expected_test_environment_sha256', None)
        if self.preserve_flags:
            if not self.only_test or not re.fullmatch(
                r'[0-9a-f]{64}', self.expected_environment_hash or ''
            ):
                raise ActivationError('Flag preservation requires TEST scope and an explicit hash')
        elif self.expected_environment_hash is not None:
            raise ActivationError('Environment hash requires explicit TEST flag preservation')
        self.protected_test_links = {}
        self.backend_link = ROOT / ('instances/test/current' if self.only_test else 'current')
        self.changed_unit = False
        self.state = {'phase': 'plan', 'database_rollback': False, 'recovery_errors': []}

    def save_state(self):
        if self.private:
            destination = self.private / 'activation.json'
            temporary = self.private / 'activation.json.new'
            temporary.write_text(json.dumps(self.state, indent=2, sort_keys=True) + '\n')
            temporary.chmod(0o600)
            os.replace(temporary, destination)

    def run(self, command, *, environment=None, username=None, label='command', output=None):
        options = {}
        if username:
            account = pwd.getpwnam(username)
            options = {
                'user': account.pw_uid,
                'group': account.pw_gid,
                'extra_groups': os.getgrouplist(username, account.pw_gid),
            }
        result = subprocess.run(
            command,
            env=environment,
            cwd=str(self.candidate / 'backend') if environment else '/tmp',
            stdout=output if output is not None else subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=self.args.command_timeout,
            check=False,
            **options,
        )
        if self.private:
            with (self.private / 'commands.private.log').open('ab') as stream:
                stream.write(('\n[' + label + ']\n').encode())
                if output is None:
                    stream.write(result.stdout)
                stream.write(result.stderr)
        if result.returncode:
            raise ActivationError('Private command failed: ' + label)
        return result.stdout if output is None else b''

    def systemd(self, action, unit):
        if self.only_production:
            allowed = {
                'radar-community-clean-production.timer',
                'radar-community-production.service',
            }
        else:
            allowed = (
                TEST_TIMERS | {'radar-community-test.service'}
                if self.only_test
                else TIMERS | {item['unit'] for item in self.instances}
            )
        if unit not in allowed:
            raise ActivationError('Unit is outside the Radar allowlist')
        return self.run(['systemctl', action, unit], label=action + ' ' + unit)

    def property(self, unit, name):
        return (
            self.run(
                ['systemctl', 'show', unit, '--property=' + name, '--value'], label='inspect unit'
            )
            .decode()
            .strip()
        )

    def environment(self, item, *, static_root=None):
        self.assert_scope(item)
        values = dict(item['environment'])
        values.update(
            PATH='/usr/bin:/bin',
            LANG='C.UTF-8',
            PYTHONDONTWRITEBYTECODE='1',
            DJANGO_SETTINGS_MODULE='radar_api.settings',
        )
        if static_root:
            values['DJANGO_STATIC_ROOT'] = str(static_root)
        return values

    def assert_scope(self, item=None):
        if self.only_production:
            items = [item] if item is not None else self.instances
            if (item is None and len(items) != 1) or any(
                value['name'] != 'production' or value['database'] != 'radar_community_prod'
                for value in items
            ):
                raise ActivationError('Only the production Radar instance is authorized')
        if self.only_test:
            items = [item] if item is not None else self.instances
            if (item is None and len(items) != 1) or any(
                value['name'] != 'test' or value['database'] != 'radar_community_test'
                for value in items
            ):
                raise ActivationError('Only the test Radar instance is authorized')

    def assert_global_unchanged(self):
        if self.only_production:
            for path, target in self.protected_test_links.items():
                if not path.is_symlink() or os.readlink(path) != target:
                    raise ActivationError('Protected TEST link changed; never overwrite it')
        if self.only_test:
            current = ROOT / 'current'
            if not current.is_symlink() or os.readlink(current) != self.global_target:
                raise ActivationError('Global production current changed; never overwrite it')

    def backup_guard(self):
        if not (self.only_test or self.only_production):
            return
        self.assert_global_unchanged()
        if self.property('radar-community-backup.service', 'ActiveState') != 'inactive':
            raise ActivationError('Shared Radar backup is running; leave it untouched')
        if self.property('radar-community-backup.timer', 'ActiveState') == 'active':
            stamp = self.property('radar-community-backup.timer', 'NextElapseUSecRealtime')
            if not stamp or stamp == 'n/a':
                raise ActivationError('Shared backup next schedule cannot be proven safe')
            raw = self.run(['date', '--date=' + stamp, '+%s'], label='read backup schedule')
            if int(raw.strip()) <= time.time() + self.args.maintenance_window_seconds:
                raise ActivationError('Shared backup is due inside the Radar maintenance window')

    def install_test_unit(self):
        if not self.only_test:
            return
        current = self.unit_dropin.read_bytes() if self.unit_dropin.exists() else None
        if current != self.unit_original:
            raise ActivationError('Test unit drop-in changed during preparation')
        if current == self.unit_new:
            return
        public_directory(self.unit_dropin.parent, SYSTEMD_ROOT)
        if self.unit_original is None:
            atomic_new_file(self.unit_dropin, self.unit_new)
        else:
            atomic_environment(self.unit_dropin, self.unit_new, self.unit_metadata)
        self.changed_unit = True
        self.run(['systemctl', 'daemon-reload'], label='reload test drop-in')
        if self.property('radar-community-test.service', 'WorkingDirectory') != str(
            self.backend_link / 'backend'
        ) or str(self.backend_link / 'venv/bin/gunicorn') not in self.property(
            'radar-community-test.service', 'ExecStart'
        ):
            raise ActivationError('Persistent test isolation was not loaded')
        self.assert_global_unchanged()

    def django(self, item, *arguments, static_root=None):
        return self.run(
            [str(self.python), 'manage.py', *arguments],
            environment=self.environment(item, static_root=static_root),
            username=item['user'],
            label=item['name'] + ' django ' + arguments[0],
        )

    def verify_candidate(self):
        for name, record in self.manifest['files'].items():
            path = self.candidate / name
            info = regular(path)
            if (
                info.st_uid != 0
                or stat.S_IMODE(info.st_mode) != record['mode']
                or info.st_size != record['size']
                or file_hash(path) != record['sha256']
            ):
                raise ActivationError('Extracted candidate differs from verified artifact')
            for parent in path.relative_to(self.candidate).parents:
                if (self.candidate / parent).is_symlink():
                    raise ActivationError('Candidate directory symlink is forbidden')

    def inspect_database(self, item):
        raw = self.run(
            [str(self.python), '-c', inspection_program()],
            environment=self.environment(item),
            username=item['user'],
            label=item['name'] + ' read-only migration plan',
        )
        result = json.loads(raw.decode().strip())
        if (
            result['database'] != item['database']
            or result['port'] != PG_PORT
            or result['debug'] is not False
            or result['prefix'] != '/backend'
            or result['flags'] != self.expected_flags(item)
        ):
            raise ActivationError('Runtime settings or database gate failed')
        for migration in result['plan']:
            special = REVIEWED_SPECIAL.get((migration['app'], migration['name']), set())
            if set(migration['operations']) - SAFE_OPERATIONS - special:
                raise ActivationError('Migration contains an unreviewed operation')
        return result

    def expected_flags(self, item):
        if self.preserve_flags:
            return environment_flags(item['environment'])
        return dict.fromkeys(RUNTIME_FLAGS, False)

    def verify_capabilities(self, item, capabilities):
        expected = self.expected_flags(item)
        if any(
            capabilities.get(key) is not expected[flag] for key, flag in CAPABILITY_FLAGS.items()
        ):
            raise ActivationError('Public/legal capabilities changed')

    def select_timers(self, listing):
        selected = []
        for line in listing.splitlines():
            fields = line.split()
            if not fields or not fields[0].startswith('radar-community-'):
                continue
            unit = fields[0]
            if self.only_test and unit not in TEST_TIMERS:
                if (
                    unit.endswith('-test.timer')
                    and self.property(unit, 'ActiveState') != 'inactive'
                ):
                    raise ActivationError('Unknown TEST writer timer requires review')
                continue
            if self.only_production and unit != 'radar-community-clean-production.timer':
                continue
            state = self.property(unit, 'ActiveState')
            if state in {'activating', 'deactivating'}:
                raise ActivationError('Radar timer is changing state')
            if state == 'active':
                if unit not in TIMERS:
                    raise ActivationError('Active Radar timer is not in the reviewed allowlist')
                if self.property(unit, 'Unit') != unit.removesuffix('.timer') + '.service':
                    raise ActivationError('Timer activates an unexpected unit')
                selected.append(unit)
        return selected

    def plan(self):
        if os.geteuid() != 0:
            raise ActivationError('Run only as root on the authorized Radar server')
        release_id(self.args.release_id)
        release_id(self.args.expected_current)
        self.verified = verify_snapshot(self.args.archive, self.args.manifest, self.args.sha256)
        if self.verified['release_id'] != self.args.release_id:
            raise ActivationError('Artifact release identity differs')
        self.candidate = ROOT / 'releases' / self.args.release_id
        if self.candidate.is_symlink() or not self.candidate.is_dir():
            raise ActivationError('Prepare the inactive candidate first')
        self.manifest = json.loads(self.args.manifest.read_bytes())
        self.verify_candidate()
        for path in (self.candidate / 'backend').rglob('*'):
            if path.is_symlink():
                raise ActivationError('Backend symlink is forbidden')
            if (
                path.is_file()
                and str(path.relative_to(self.candidate)) not in self.manifest['files']
            ):
                if path.suffix != '.pyc' or '__pycache__' not in path.parts:
                    raise ActivationError('Unmanifested backend file')
        requirements = self.candidate / 'backend/requirements.txt'
        dependency_hash = file_hash(requirements)
        runtime = ROOT / 'venvs' / (dependency_hash[:20] + '-runtime')
        if (
            not (self.candidate / 'venv').is_symlink()
            or (self.candidate / 'venv').resolve() != runtime
            or (runtime / 'radar-requirements.sha256').read_text().strip() != dependency_hash
        ):
            raise ActivationError('Runtime dependencies differ from prepared candidate')
        self.python = runtime / 'bin/python'
        current = ROOT / 'current'
        if (
            not current.is_symlink()
            or current.resolve() != ROOT / 'releases' / self.args.expected_current
        ):
            raise ActivationError('Active backend changed since operator inspection')
        self.global_target = os.readlink(current)
        if self.only_production:
            for path in (
                ROOT / 'instances/test/current',
                WEB_ROOT / 'test.radarcultural.mx/current',
            ):
                if not path.is_symlink():
                    raise ActivationError('Expected isolated TEST link is missing')
                self.protected_test_links[path] = os.readlink(path)
        if self.only_test:
            self.links = {self.backend_link: None}
            expected_unit_link = current
            if self.backend_link.is_symlink():
                expected = getattr(self.args, 'expected_test_current', None)
                if not expected:
                    raise ActivationError('Existing test backend needs --expected-test-current')
                release_id(expected)
                if self.backend_link.resolve() != ROOT / 'releases' / expected:
                    raise ActivationError('Isolated test backend changed since inspection')
                self.links[self.backend_link] = os.readlink(self.backend_link)
                expected_unit_link = self.backend_link
            elif self.backend_link.exists():
                raise ActivationError('Test backend current must be a symlink or absent')
            self.unit_dropin = (
                SYSTEMD_ROOT / 'radar-community-test.service.d/90-radar-test-release.conf'
            )
            self.unit_original = None
            self.unit_metadata = None
            if self.unit_dropin.exists() or self.unit_dropin.is_symlink():
                self.unit_metadata = regular(self.unit_dropin)
                if self.unit_metadata.st_uid != 0 or self.unit_metadata.st_mode & 0o022:
                    raise ActivationError('Test unit drop-in must be root-owned and not writable')
                self.unit_original = self.unit_dropin.read_bytes()
        else:
            self.links = {current: os.readlink(current)}
            expected_unit_link = current
        self.frontend_roots = []
        selected = [
            item
            for item in INSTANCES
            if (not self.only_test or item[0] == 'test')
            and (not self.only_production or item[0] == 'production')
        ]
        for name, user, database, host, api_port, nginx_port in selected:
            env_path = ENV_ROOT / (name + '.env')
            if self.preserve_flags:
                raw, values, actual_database = read_environment(
                    env_path, preserve_flags=True, expected_sha256=self.expected_environment_hash
                )
            else:
                raw, values, actual_database = read_environment(env_path)
            if actual_database != database:
                raise ActivationError('Database is outside the exact instance allowlist')
            old_static = Path(values.get('DJANGO_STATIC_ROOT', ''))
            base = STATE / name
            if (
                not old_static.is_absolute()
                or '..' in old_static.parts
                or not old_static.resolve(strict=True).is_relative_to(base.resolve(strict=True))
            ):
                raise ActivationError('Static directory is outside the Radar instance')
            link = WEB_ROOT / host / 'current'
            if not link.is_symlink() or not link.resolve().is_relative_to(ROOT):
                raise ActivationError('Unexpected frontend link')
            self.links[link] = os.readlink(link)
            self.frontend_roots.append(link.resolve())
            item = {
                'name': name,
                'user': user,
                'database': database,
                'host': host,
                'api_port': api_port,
                'nginx_port': nginx_port,
                'unit': 'radar-community-' + name + '.service',
                'env_path': env_path,
                'raw': raw,
                'metadata': env_path.lstat(),
                'environment': values,
                'old_static': old_static,
                'new_static': base / 'static-releases' / self.args.release_id,
            }
            if item['new_static'].exists():
                raise ActivationError('Static release already exists')
            self.instances.append(item)
            if (
                self.property(item['unit'], 'User') != user
                or self.property(item['unit'], 'WorkingDirectory')
                != str(expected_unit_link / 'backend')
                or str(expected_unit_link / 'venv/') not in self.property(item['unit'], 'ExecStart')
                or (
                    str(env_path) not in self.property(item['unit'], 'EnvironmentFiles')
                    and ('DJANGO_ENV_FILE=' + str(env_path))
                    not in self.property(item['unit'], 'Environment')
                )
                or self.property(item['unit'], 'ActiveState') != 'active'
            ):
                raise ActivationError('Unexpected or inactive Radar service definition')
            if self.only_test:
                command = test_unit_command(
                    self.property(item['unit'], 'ExecStart'), expected_unit_link, self.backend_link
                )
                self.unit_new = (
                    '[Service]\nWorkingDirectory='
                    + str(self.backend_link / 'backend')
                    + '\nExecStart=\nExecStart='
                    + command
                    + '\n'
                ).encode()
            item['inspection'] = self.inspect_database(item)
            item['inspection']['environment_sha256'] = hashlib.sha256(raw).hexdigest()
        listing = self.run(
            ['systemctl', 'list-units', '--all', '--type=timer', '--no-legend', '--plain'],
            label='inspect timers',
        ).decode()
        self.active_timers = self.select_timers(listing)
        suffix = self.args.release_id + (
            '-test' if self.only_test else '-production' if self.only_production else ''
        )
        self.deployment = ROOT / 'deployments' / suffix
        self.private_path = STATE / 'activations' / suffix
        private = self.private_path
        if self.deployment.exists() or private.exists():
            raise ActivationError('Activation state/overlay already exists; inspect it manually')
        self.backup_guard()
        return {
            'ok': True,
            'mode': 'plan',
            'scope': 'test_only'
            if self.only_test
            else 'production_only'
            if self.only_production
            else 'both',
            'global_current_will_change': not self.only_test,
            'preserve_existing_feature_flags': self.preserve_flags,
            'release_id': self.args.release_id,
            'artifact_sha256': self.verified['archive_sha256'],
            'pause_active_radar_timers': self.active_timers,
            'instances': {item['name']: item['inspection'] for item in self.instances},
            'database_writes': False,
            'links_changed': False,
        }

    def capture_rows(self, item, *, comparison=False):
        import psycopg

        self.assert_scope(item)
        destination = self.private / (item['name'] + '.rows.sqlite3')
        with psycopg.connect(item['environment']['DATABASE_URL'], connect_timeout=5) as connection:
            result = (
                compare(connection, destination, [item['database']])
                if comparison
                else capture(connection, destination, [item['database']])
            )
        (
            self.private / (item['name'] + ('.after.json' if comparison else '.before.json'))
        ).write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
        if result['ok'] is not True:
            self.integrity_failed = True
            self.state['integrity_failed'] = True
            raise ActivationError('Original rows/schema changed; activation is forbidden')
        return result

    def prepare_files(self):
        self.assert_scope()
        public_directory(self.deployment, ROOT)
        frontend = self.deployment / 'frontend'
        public_directory(frontend, ROOT)
        merge_tree(self.candidate / 'frontend/dist', frontend)
        for source in set(self.frontend_roots):
            merge_tree(source / 'assets', frontend / 'assets')
        for item in self.instances:
            public_directory(item['new_static'], STATE)
            retained = retain_hashed_static(item['old_static'], item['new_static'])
            account = pwd.getpwnam(item['user'])
            for path in [item['new_static'], *item['new_static'].rglob('*')]:
                os.chown(path, account.pw_uid, account.pw_gid)
                path.chmod(0o755 if path.is_dir() else 0o644)
            self.django(item, 'collectstatic', '--noinput', static_root=item['new_static'])
            for path in [item['new_static'], *item['new_static'].rglob('*')]:
                if path.is_symlink():
                    raise ActivationError('Generated static symlink is forbidden')
                os.chown(path, 0, 0)
                path.chmod(0o755 if path.is_dir() else 0o644)
            for relative, expected in retained.items():
                if file_hash(item['new_static'] / relative) != expected:
                    raise ActivationError('collectstatic changed an old hashed asset')
            self.django(item, 'check', '--deploy', static_root=item['new_static'])

    def pause_timers(self):
        self.backup_guard()
        for unit in self.active_timers:
            self.systemd('stop', unit)
            self.paused.append(unit)
            self.state['paused_timers'] = self.paused
            self.save_state()
        deadline = time.monotonic() + 120
        waiting = set(self.paused) | (TEST_TIMERS if self.only_test else set())
        while any(
            self.property(unit.removesuffix('.timer') + '.service', 'ActiveState')
            in {'active', 'activating', 'deactivating'}
            for unit in waiting
        ):
            if time.monotonic() > deadline:
                raise ActivationError('Radar maintenance job did not finish')
            time.sleep(1)

    def health(self, item):
        self.assert_scope(item)
        self.assert_global_unchanged()

        def get(port, path):
            connection = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
            try:
                connection.request(
                    'GET',
                    path,
                    headers={
                        'Host': item['host'],
                        'X-Forwarded-Proto': 'https',
                        'User-Agent': 'Radar-Release-Verification/1.0',
                    },
                )
                response = connection.getresponse()
                body = response.read(4 * 1024 * 1024 + 1)
                if response.status != 200 or len(body) > 4 * 1024 * 1024:
                    raise ActivationError('Loopback HTTP gate failed')
                return body
            finally:
                connection.close()

        status_data = json.loads(get(item['api_port'], '/backend/api/v1/status/'))
        if status_data.get('status') != 'ok' or status_data.get('service') != 'radar-cultural-api':
            raise ActivationError('Unexpected API health identity')
        capabilities = json.loads(get(item['api_port'], '/backend/api/v1/auth/capabilities/'))
        self.verify_capabilities(item, capabilities)
        events = json.loads(get(item['api_port'], '/backend/api/v1/events/?page_size=1'))
        if not isinstance(events.get('results'), list) or 'count' not in events:
            raise ActivationError('Catalog database read failed')
        proxied = json.loads(get(item['nginx_port'], '/backend/api/v1/status/'))
        if proxied.get('service') != 'radar-cultural-api' or proxied.get('status') != 'ok':
            raise ActivationError('Nginx API proxy health failed')
        frontend = get(item['nginx_port'], '/')
        if hashlib.sha256(frontend).hexdigest() != file_hash(
            self.deployment / 'frontend/index.html'
        ):
            raise ActivationError('Nginx is not serving the candidate frontend')
        assets = sorted((self.deployment / 'frontend/assets').rglob('*'))
        probes = [path for path in assets if path.is_file() and path.suffix in {'.js', '.css'}][:3]
        if not probes:
            raise ActivationError('Frontend has no asset probes')
        for path in probes:
            route = '/' + path.relative_to(self.deployment / 'frontend').as_posix()
            if hashlib.sha256(get(item['nginx_port'], route)).hexdigest() != file_hash(path):
                raise ActivationError('Frontend asset bytes differ through Nginx')
        static_manifest = json.loads((item['new_static'] / 'staticfiles.json').read_bytes())
        static_paths = static_manifest['paths']
        relative = safe_relative(static_paths['admin/css/base.css'])
        if hashlib.sha256(
            get(item['api_port'], '/backend/backend-static/' + relative.as_posix())
        ).hexdigest() != file_hash(item['new_static'] / relative):
            raise ActivationError('Backend hashed static bytes differ')

    def rollback(self):
        errors = self.state['recovery_errors']
        try:
            self.assert_global_unchanged()
        except ActivationError:
            errors.append('global current changed externally; never restored')
        if self.switched:
            for item in self.instances:
                try:
                    self.systemd('stop', item['unit'])
                except BaseException:
                    errors.append('stop ' + item['unit'])
            for path in reversed(self.changed_links):
                try:
                    expected = (
                        self.candidate
                        if path == self.backend_link
                        else self.deployment / 'frontend'
                    )
                    if not path.is_symlink() or path.resolve() != expected:
                        raise ActivationError('Concurrent link change requires inspection')
                    if self.links[path] is None:
                        path.unlink()
                    else:
                        atomic_link(path, self.links[path])
                except BaseException:
                    errors.append('restore link ' + str(path))
            for item in reversed(self.changed_environments):
                try:
                    if item['env_path'].read_bytes() != replace_static_root(
                        item['raw'], item['new_static']
                    ):
                        raise ActivationError('Concurrent environment change requires inspection')
                    atomic_environment(item['env_path'], item['raw'], item['metadata'])
                except BaseException:
                    errors.append('restore environment ' + item['name'])
            if self.changed_unit:
                try:
                    if self.unit_dropin.read_bytes() != self.unit_new:
                        raise ActivationError('Concurrent test drop-in change')
                    if self.unit_original is None:
                        self.unit_dropin.unlink()
                    else:
                        atomic_environment(self.unit_dropin, self.unit_original, self.unit_metadata)
                    self.run(['systemctl', 'daemon-reload'], label='restore test drop-in')
                except BaseException:
                    errors.append('restore test unit drop-in')
        if self.stopped and not self.integrity_failed and not errors:
            for item in self.instances:
                try:
                    self.systemd('start', item['unit'])
                except BaseException:
                    errors.append('start ' + item['unit'])
        self.state['phase'] = (
            'failed_integrity_requires_inspection'
            if self.integrity_failed
            else 'failed_code_rollback_attempted'
        )
        self.save_state()

    def apply(self):
        self.assert_scope()
        self.assert_global_unchanged()
        for item in self.instances:
            expected = getattr(self.args, 'approved_plan_' + item['name'])
            if not expected or expected != item['inspection']['plan_sha256']:
                raise ActivationError('Explicit reviewed migration-plan hash is required')
        private = getattr(self, 'private_path', STATE / 'activations' / self.args.release_id)
        public_directory(private.parent, STATE)
        private.mkdir(mode=0o700)
        private.chmod(0o700)
        self.private = private
        self.state.update(
            phase='preparing',
            release_id=self.args.release_id,
            artifact_sha256=self.verified['archive_sha256'],
            links={str(path): target for path, target in self.links.items()},
        )
        if self.only_test:
            self.state['global_current_unchanged'] = self.global_target
            self.state['test_dropin_existed'] = self.unit_original is not None
            if self.unit_original is not None:
                (private / 'test.unit-dropin.backup').write_bytes(self.unit_original)
                self.state['test_dropin_metadata'] = {
                    'uid': self.unit_metadata.st_uid,
                    'gid': self.unit_metadata.st_gid,
                    'mode': stat.S_IMODE(self.unit_metadata.st_mode),
                }
        for item in self.instances:
            (private / (item['name'] + '.env.backup')).write_bytes(item['raw'])
            self.state[item['name']] = {
                'env_uid': item['metadata'].st_uid,
                'env_gid': item['metadata'].st_gid,
                'env_mode': stat.S_IMODE(item['metadata'].st_mode),
                'old_static': str(item['old_static']),
                'new_static': str(item['new_static']),
                'plan_sha256': item['inspection']['plan_sha256'],
                'environment_sha256': hashlib.sha256(item['raw']).hexdigest(),
            }
        self.save_state()
        try:
            required = sum(item['inspection']['database_bytes'] for item in self.instances) * 3
            if shutil.disk_usage(STATE).free < max(required, 64 * 1024 * 1024):
                raise ActivationError('Insufficient private backup/gate disk space')
            self.prepare_files()
            self.pause_timers()
            self.backup_guard()
            self.stopped = True
            for item in self.instances:
                self.systemd('stop', item['unit'])
            self.state['phase'] = 'quiesced_backup_and_capture'
            self.save_state()
            for item in self.instances:
                if self.inspect_database(item)['plan_sha256'] != item['inspection']['plan_sha256']:
                    raise ActivationError('Migration plan changed after quiescing')
                dump = private / (item['name'] + '.dump')
                with dump.open('xb') as stream:
                    self.run(
                        [
                            'runuser',
                            '-u',
                            'postgres',
                            '--',
                            str(PG_BIN / 'pg_dump'),
                            '--host=/var/run/postgresql',
                            '--port=' + str(PG_PORT),
                            '--format=custom',
                            '--dbname=' + item['database'],
                        ],
                        output=stream,
                        label=item['name'] + ' private pg_dump',
                    )
                self.run([str(PG_BIN / 'pg_restore'), '--list', str(dump)], label='verify backup')
                self.state[item['name']]['backup_sha256'] = file_hash(dump)
                self.capture_rows(item)
            self.state['phase'] = 'migrating_additions'
            self.save_state()
            self.verify_candidate()
            self.backup_guard()
            # Until every post-migration comparison passes, restoration of data is
            # unproven. Leave APIs stopped on any migration/gate error for inspection.
            self.integrity_failed = True
            for item in self.instances:
                self.django(item, 'migrate', '--noinput', static_root=item['new_static'])
                self.capture_rows(item, comparison=True)
                self.django(item, 'migrate', '--check', static_root=item['new_static'])
            self.backup_guard()
            self.integrity_failed = False
            self.state['phase'] = 'preservation_gates_passed'
            self.save_state()
            self.verify_candidate()
            for path, target in self.links.items():
                matches = (
                    not path.exists() and not path.is_symlink()
                    if target is None
                    else path.is_symlink() and os.readlink(path) == target
                )
                if not matches:
                    raise ActivationError('An active link changed during preparation')
            for item in self.instances:
                if item['env_path'].read_bytes() != item['raw']:
                    raise ActivationError('Protected environment changed during preparation')
            # The rollback flag is set before the first mutable activation operation.
            self.switched = True
            for item in self.instances:
                atomic_environment(
                    item['env_path'],
                    replace_static_root(item['raw'], item['new_static']),
                    item['metadata'],
                )
                self.changed_environments.append(item)
            public_directory(self.backend_link.parent, ROOT)
            atomic_link(self.backend_link, self.candidate)
            self.changed_links.append(self.backend_link)
            for item in self.instances:
                link = WEB_ROOT / item['host'] / 'current'
                atomic_link(link, self.deployment / 'frontend')
                self.changed_links.append(link)
            self.install_test_unit()
            self.assert_global_unchanged()
            for item in self.instances:
                self.systemd('start', item['unit'])
            deadline = time.monotonic() + 60
            while True:
                try:
                    for item in self.instances:
                        self.health(item)
                    break
                except (OSError, ValueError, ActivationError, http.client.HTTPException):
                    if time.monotonic() >= deadline:
                        raise ActivationError('Candidate loopback health did not pass') from None
                    time.sleep(2)
            self.assert_global_unchanged()
            self.state['phase'] = 'activated_loopback_verified'
            self.save_state()
            return {
                'ok': True,
                'scope': 'test_only'
                if self.only_test
                else 'production_only'
                if self.only_production
                else 'both',
                'global_current_changed': not self.only_test,
                'release_id': self.args.release_id,
                'loopback_verified': True,
                'public_domain_verified': False,
                'database_rows_preserved': True,
                'private_state': str(private),
            }
        except BaseException:
            self.rollback()
            raise
        finally:
            for unit in self.paused:
                try:
                    self.systemd('start', unit)
                except BaseException:
                    self.state['recovery_errors'].append('restore timer ' + unit)
            self.save_state()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--release-id', required=True)
    parser.add_argument('--expected-current', required=True)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument('--only-test', action='store_true')
    scope.add_argument('--only-production', action='store_true')
    parser.add_argument('--expected-test-current')
    parser.add_argument('--preserve-existing-feature-flags', action='store_true')
    parser.add_argument('--expected-test-environment-sha256')
    parser.add_argument('--maintenance-window-seconds', type=int, default=900)
    parser.add_argument('--approved-plan-test')
    parser.add_argument('--approved-plan-production')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--command-timeout', type=int, default=300)
    args = parser.parse_args()
    if not 10 <= args.command_timeout <= 1800:
        parser.error('command-timeout must be between 10 and 1800 seconds')
    if not 60 <= args.maintenance_window_seconds <= 3600:
        parser.error('maintenance-window-seconds must be between 60 and 3600 seconds')
    os.umask(0o077)
    activation = Activator(args)
    lock = None
    try:
        if args.apply:
            lock_path = STATE / 'activation.lock'
            lock = os.open(lock_path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = activation.plan()
        if args.apply:

            def interrupted(_signum, _frame):
                raise ActivationError('Activation interrupted')

            signal.signal(signal.SIGTERM, interrupted)
            result = activation.apply()
            if activation.state['recovery_errors']:
                raise ActivationError('Timer recovery requires operator attention')
        print(json.dumps(result, sort_keys=True))
        return 0
    except BaseException as error:
        if isinstance(error, SystemExit):
            raise
        print(
            json.dumps(
                {
                    'ok': False,
                    'error': type(error).__name__,
                    'phase': activation.state['phase'],
                    'recovery_errors': activation.state['recovery_errors'],
                    'private_state': str(activation.private) if activation.private else None,
                    'database_restore_attempted': False,
                },
                sort_keys=True,
            )
        )
        return 1
    finally:
        if lock is not None:
            os.close(lock)


if __name__ == '__main__':
    raise SystemExit(main())
