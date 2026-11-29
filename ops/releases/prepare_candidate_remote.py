#!/usr/bin/env python3
"""Prepare an inactive Radar artifact and an isolated validation DB; never activate it."""

import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import tarfile
from pathlib import Path

from verify_snapshot import verify_snapshot

ROOT = Path('/opt/radar-community')
PG_PORT = '55433'


def postgres(*arguments, input=None):
    return subprocess.run(
        ['runuser', '-u', 'postgres', '--', *arguments],
        input=input,
        text=True,
        capture_output=True,
        check=True,
        cwd='/tmp',
    )


def environment(candidate, private, *, development):
    # These contain public dependencies and must be traversable by both Radar
    # service users. Keep the caller's private umask for credentials and logs.
    (ROOT / 'venvs').mkdir(exist_ok=True, mode=0o755)
    (ROOT / 'venvs').chmod(0o755)
    filename = 'requirements-dev.txt' if development else 'requirements.txt'
    requirement = candidate / 'backend' / filename
    digest = hashlib.sha256(requirement.read_bytes()).hexdigest()
    destination = ROOT / 'venvs' / (digest[:20] + ('-dev' if development else '-runtime'))
    marker = destination / 'radar-requirements.sha256'
    if marker.exists():
        if marker.read_text().strip() != digest:
            raise ValueError('Dependency environment identity mismatch')
    else:
        if destination.exists():
            raise ValueError('Incomplete dependency environment requires inspection')
        previous_umask = os.umask(0o022)
        try:
            subprocess.run([sys.executable, '-m', 'venv', str(destination)], check=True)
        finally:
            os.umask(previous_umask)
        env = dict(os.environ, PIP_CONFIG_FILE='/dev/null', PIP_EXTRA_INDEX_URL='')
        with (private / (filename + '.install.log')).open('w') as log:
            previous_umask = os.umask(0o022)
            try:
                subprocess.run(
                    [
                        str(destination / 'bin/python'),
                        '-m',
                        'pip',
                        'install',
                        '--disable-pip-version-check',
                        '--index-url',
                        'https://pypi.org/simple',
                        '--requirement',
                        str(requirement),
                    ],
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=True,
                )
            finally:
                os.umask(previous_umask)
            subprocess.run(
                [str(destination / 'bin/python'), '-m', 'pip', 'check'],
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )
        marker.write_text(digest + '\n')
    return destination


def prepare(args):
    if os.geteuid() != 0 or not Path('/usr/lib/postgresql/17/bin/createdb').is_file():
        raise ValueError('Run only on the authorized Radar server')
    if not re.fullmatch(r'20[0-9]{6}-[a-z0-9-]{1,60}', args.release_id):
        raise ValueError('Invalid candidate name')
    if not re.fullmatch(r'radar_goal_validation_[a-z0-9_]{1,30}', args.database):
        raise ValueError('Only a new isolated Radar validation DB is allowed')
    verified = verify_snapshot(args.archive, args.manifest, args.sha256)
    if verified['release_id'] != args.release_id:
        raise ValueError('Artifact identity mismatch')
    candidate = ROOT / 'releases' / args.release_id
    private = Path('/var/lib/radar-community/validation') / args.release_id
    if candidate.exists() or private.exists():
        raise ValueError('Refusing to overwrite an existing candidate or validation state')
    candidate.mkdir(parents=True)
    private.mkdir(parents=True, mode=0o700)
    os.chmod(private, 0o700)
    with tarfile.open(args.archive, 'r:gz') as archive:
        archive.extractall(candidate, filter='data')
    # Python's data filter may add owner-write permission; restore signed modes.
    manifest = json.loads(args.manifest.read_bytes())
    for relative, record in manifest['files'].items():
        path = candidate / relative
        if hashlib.sha256(path.read_bytes()).hexdigest() != record['sha256']:
            raise ValueError('Extracted file content differs from the manifest')
        path.chmod(record['mode'])
    for path in [candidate, *candidate.rglob('*')]:
        os.chown(path, 0, 0)
        if path.is_dir():
            path.chmod(0o755)
    runtime = environment(candidate, private, development=False)
    development = environment(candidate, private, development=True)
    (candidate / 'venv').symlink_to(runtime)
    (candidate / 'dev-venv').symlink_to(development)
    role = args.database
    exists = postgres(
        '/usr/lib/postgresql/17/bin/psql',
        '-p',
        PG_PORT,
        '-At',
        '-d',
        'postgres',
        '-c',
        f"SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='{role}') "
        f"OR EXISTS(SELECT 1 FROM pg_database WHERE datname='{args.database}');",
    ).stdout.strip()
    if exists != 'f':
        raise ValueError('Validation database or role already exists; nothing overwritten')
    password = secrets.token_urlsafe(36)
    dsn = f'postgresql://{role}:{password}@127.0.0.1:{PG_PORT}/{args.database}'
    values = {
        'DEBUG': 'True',
        'DJANGO_SECRET_KEY': secrets.token_urlsafe(64),
        'DATABASE_URL': dsn,
        'DJANGO_ALLOWED_HOSTS': 'localhost,127.0.0.1,testserver',
        'FRONTEND_ORIGIN': 'http://127.0.0.1:5174',
        'PUBLIC_ACCOUNTS_ENABLED': 'True',
        'COMMUNITY_CONTRIBUTIONS_ENABLED': 'True',
        'SITE_INTEGRATIONS_ENABLED': 'True',
        'COMMUNITY_PROPOSALS_ENABLED': 'True',
    }
    with (private / 'validation.env').open('x') as file:
        for key, value in values.items():
            file.write(key + '=' + json.dumps(value) + '\n')
    (private / 'validation.env').chmod(0o600)
    postgres(
        '/usr/lib/postgresql/17/bin/psql',
        '-p',
        PG_PORT,
        '-q',
        '-v',
        'ON_ERROR_STOP=1',
        '-d',
        'postgres',
        input=f"CREATE ROLE {role} LOGIN CREATEDB PASSWORD '{password}';",
    )
    postgres('/usr/lib/postgresql/17/bin/createdb', '-p', PG_PORT, '-O', role, args.database)
    report = {
        'candidate': str(candidate),
        'environment': str(private / 'validation.env'),
        'database': args.database,
        'role': role,
        'active_release_changed': False,
        'artifact_sha256': verified['archive_sha256'],
    }
    (private / 'preparation.json').write_text(json.dumps(report, indent=2) + '\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--release-id', required=True)
    parser.add_argument('--database', required=True)
    options = parser.parse_args()
    os.umask(0o077)
    print(json.dumps(prepare(options)))
