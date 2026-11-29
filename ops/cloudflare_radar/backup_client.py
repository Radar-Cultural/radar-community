#!/usr/bin/python3
"""Encrypt Radar backups locally and use the isolated Cloudflare operations gateway."""

import argparse
import fcntl
import hashlib
import json
import os
import struct
import subprocess
from datetime import UTC
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

MAGIC = b'RADAR-BACKUP\x01'
MAX_BYTES = 80 * 1024 * 1024


def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def encrypt_stream(source, destination, key, metadata):
    encoded = json.dumps(metadata, sort_keys=True).encode()
    if len(key) != 32 or len(encoded) > 4096:
        raise ValueError('Invalid encryption parameters')
    nonce = os.urandom(12)
    header = MAGIC + struct.pack('!H', len(encoded)) + encoded + nonce
    cipher = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
    cipher.authenticate_additional_data(header)
    digest = hashlib.sha256()
    destination.write(header)
    for block in iter(lambda: source.read(1024 * 1024), b''):
        digest.update(block)
        destination.write(cipher.update(block))
        if destination.tell() > MAX_BYTES - 16:
            raise ValueError('Backup exceeds 80 MiB; external copy requires resizing')
    destination.write(cipher.finalize())
    destination.write(cipher.tag)
    return digest.hexdigest()


def decrypt_file(source, destination, key):
    source, destination = Path(source), Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError('Refusing to overwrite restore destination')
    temporary = destination.with_name(destination.name + '.partial')
    created_temporary = False
    try:
        with source.open('rb') as data:
            if data.read(len(MAGIC)) != MAGIC:
                raise ValueError('Unknown backup format')
            size_bytes = data.read(2)
            size = struct.unpack('!H', size_bytes)[0]
            if size > 4096:
                raise ValueError('Invalid backup header')
            encoded = data.read(size)
            nonce = data.read(12)
            header = MAGIC + size_bytes + encoded + nonce
            total = source.stat().st_size
            encrypted_size = total - len(header) - 16
            if encrypted_size < 0 or len(nonce) != 12:
                raise ValueError('Truncated backup')
            data.seek(total - 16)
            tag = data.read(16)
            data.seek(len(header))
            cipher = Cipher(algorithms.AES(key), modes.GCM(nonce, tag)).decryptor()
            cipher.authenticate_additional_data(header)
            fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            created_temporary = True
            with os.fdopen(fd, 'wb') as output:
                remaining = encrypted_size
                while remaining:
                    block = data.read(min(1024 * 1024, remaining))
                    if not block:
                        raise ValueError('Truncated backup')
                    remaining -= len(block)
                    output.write(cipher.update(block))
                output.write(cipher.finalize())
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, destination)
            return json.loads(encoded)
    except BaseException:
        if created_temporary:
            temporary.unlink(missing_ok=True)
        raise


def configuration(path):
    config = json.loads(Path(path).read_text())
    if not config.get('enabled'):
        raise ValueError('Radar operations gateway is not activated yet')
    url = urlsplit(config['endpoint'])
    if (
        url.scheme != 'https'
        or url.username
        or url.password
        or url.query
        or url.fragment
        or url.path not in ('', '/')
    ):
        raise ValueError('Operations endpoint must be a plain HTTPS origin')
    return config


def heartbeat(config):
    healthy = (
        subprocess.run(['/usr/local/sbin/radar-community-health'], capture_output=True).returncode
        == 0
    )
    status_file = Path('/var/lib/radar-community/external-upload-status.json')
    backup_ok = (
        json.loads(status_file.read_text()).get('ok', False) if status_file.exists() else False
    )
    body = json.dumps({'ok': healthy, 'backup_ok': backup_ok}).encode()
    request = Request(
        config['endpoint'].rstrip('/') + '/heartbeat',
        data=body,
        method='POST',
        headers={
            'Authorization': 'Bearer ' + config['upload_token'],
            'Content-Type': 'application/json',
            'Content-Length': str(len(body)),
            'User-Agent': 'RadarBackup/1.0',
        },
    )
    with urlopen(request, timeout=20) as response:
        if response.status != 200:
            raise ValueError('Heartbeat was not accepted')
    if not healthy:
        raise RuntimeError('Radar health failed; failure heartbeat delivered')


def upload(config, slot):
    if not config.get('backup_enabled'):
        raise ValueError('External Radar backup is pending R2 activation')
    cache = Path('/var/backups/radar-community/external-cache')
    cache.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(cache / 'upload.lock', os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(fd, 'a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _upload_locked(config, slot)


def _upload_locked(config, slot):
    import requests

    base = Path('/var/backups/radar-community')
    complete = sorted(p for p in base.iterdir() if p.is_dir() and (p / 'COMPLETE').is_file())
    if not complete:
        raise ValueError('No completed local backup')
    backup = complete[-1]
    cache = base / 'external-cache'
    cache.mkdir(mode=0o700, exist_ok=True)
    target = cache / (backup.name + '.rcb')
    record = target.with_suffix('.json')
    if not target.exists():
        partial = target.with_suffix('.partial')
        # The exclusive lock makes interrupted local packaging safe to retry.
        partial.unlink(missing_ok=True)
        record.unlink(missing_ok=True)
        key = Path(config['encryption_key_file']).read_bytes()
        process = subprocess.Popen(
            ['tar', 'czf', '-', '-C', str(base), backup.name], stdout=subprocess.PIPE
        )
        try:
            fd = os.open(partial, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, 'wb') as output:
                source_digest = encrypt_stream(
                    process.stdout,
                    output,
                    key,
                    {'backup': backup.name, 'format': 'tar.gz', 'version': 1},
                )
                output.flush()
                os.fsync(output.fileno())
            if process.wait(timeout=30):
                raise RuntimeError('Local archive creation failed')
            fd = os.open(record, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, 'w') as file:
                json.dump({'source_sha256': source_digest, 'backup': backup.name}, file)
            os.replace(partial, target)
        except BaseException:
            process.kill()
            process.wait()
            partial.unlink(missing_ok=True)
            record.unlink(missing_ok=True)
            raise
        finally:
            process.stdout.close()
    digest = file_sha256(target)
    record_data = json.loads(record.read_text())
    from datetime import datetime

    day = datetime.now(UTC).date().isoformat()
    url = config['endpoint'].rstrip('/') + f'/backups/{day}/{slot}'
    with target.open('rb') as body:
        response = requests.put(
            url,
            data=body,
            timeout=(10, 180),
            allow_redirects=False,
            headers={
                'Authorization': 'Bearer ' + config['upload_token'],
                'Content-Type': 'application/octet-stream',
                'Content-Length': str(target.stat().st_size),
                'X-Backup-SHA256': digest,
                'X-Source-SHA256': record_data['source_sha256'],
                'User-Agent': 'RadarBackup/1.0',
            },
        )
    if response.status_code not in (201, 409):
        raise RuntimeError(f'External upload failed: HTTP {response.status_code}')
    result = response.json()
    if result.get('source_sha256') != record_data['source_sha256']:
        raise RuntimeError(
            'Daily backup slot already contains a different archive; existing backup preserved'
        )
    receipt = cache / (backup.name + '.receipt.json')
    receipt.write_text(json.dumps(result))
    receipt.chmod(0o600)
    # Remove only our encrypted caches older than the retained local backups.
    retained = {p.name for p in complete}
    for path in cache.iterdir():
        if path.name.split('.')[0] not in retained and path.suffix in ('.rcb', '.json'):
            path.unlink()
    print('External encrypted backup verified:', result['key'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('upload', 'heartbeat', 'decrypt'))
    parser.add_argument('--config', default='/etc/radar-community/external.private.json')
    parser.add_argument('--slot', choices=('manual', 'scheduled'), default='scheduled')
    parser.add_argument('--source')
    parser.add_argument('--destination')
    parser.add_argument('--key')
    args = parser.parse_args()
    if args.action == 'decrypt':
        decrypt_file(args.source, args.destination, Path(args.key).read_bytes())
        print('Backup authenticated and decrypted')
    elif args.action == 'heartbeat':
        heartbeat(configuration(args.config))
    else:
        import datetime

        status_file = Path('/var/lib/radar-community/external-upload-status.json')
        try:
            upload(configuration(args.config), args.slot)
        except Exception:
            status_file.write_text(
                json.dumps({'ok': False, 'at': datetime.datetime.now(datetime.UTC).isoformat()})
            )
            status_file.chmod(0o600)
            raise
        status_file.write_text(
            json.dumps({'ok': True, 'at': datetime.datetime.now(datetime.UTC).isoformat()})
        )
        status_file.chmod(0o600)
