#!/usr/bin/env python3
"""Read-only PostgreSQL migration gate backed by private, disk-based row hashes."""

import argparse
import hashlib
import json
import os
import re
import sqlite3
import stat
import tempfile
from datetime import UTC, datetime
from pathlib import Path


class VerificationError(Exception):
    pass


def allow_database(name, allowed):
    if (
        len(name) > 63
        or not re.fullmatch(r'(?:radar_|test_radar_)[a-z0-9_]+', name)
        or name not in allowed
    ):
        raise VerificationError('Database is outside the explicit Radar allowlist')


def new_ledger(path):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    ledger = sqlite3.connect(path)
    ledger.executescript("""
        PRAGMA journal_mode=DELETE;
        CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE tables (id INTEGER PRIMARY KEY, schema_name TEXT NOT NULL,
          table_name TEXT NOT NULL, columns_json TEXT NOT NULL, pk_json TEXT NOT NULL,
          UNIQUE(schema_name, table_name));
        CREATE TABLE rows (table_id INTEGER NOT NULL, key_hash TEXT NOT NULL,
          row_hash TEXT NOT NULL, copies INTEGER NOT NULL, remaining INTEGER NOT NULL,
          PRIMARY KEY(table_id, key_hash, row_hash)) WITHOUT ROWID;
    """)
    return ledger


def record_hash(ledger, table_id, key_hash, row_hash):
    ledger.execute(
        """INSERT INTO rows VALUES (?, ?, ?, 1, 1)
      ON CONFLICT(table_id,key_hash,row_hash) DO UPDATE SET copies=copies+1,
      remaining=remaining+1""",
        (table_id, key_hash, row_hash),
    )


def compare_hash(ledger, table_id, key_hash, row_hash, has_pk):
    if has_pk:
        baseline = ledger.execute(
            'SELECT row_hash, remaining FROM rows WHERE table_id=? AND key_hash=?',
            (table_id, key_hash),
        ).fetchall()
        if not baseline:
            return 'added'
        if len(baseline) != 1 or baseline[0][1] != 1:
            raise VerificationError('Duplicate original primary-key digest')
        ledger.execute(
            'UPDATE rows SET remaining=0 WHERE table_id=? AND key_hash=?',
            (table_id, key_hash),
        )
        return 'unchanged' if baseline[0][0] == row_hash else 'changed'
    original = ledger.execute(
        'SELECT remaining FROM rows WHERE table_id=? AND key_hash=? AND row_hash=?',
        (table_id, row_hash, row_hash),
    ).fetchone()
    if not original or original[0] == 0:
        return 'added'
    ledger.execute(
        """UPDATE rows SET remaining=remaining-1
      WHERE table_id=? AND key_hash=? AND row_hash=?""",
        (table_id, row_hash, row_hash),
    )
    return 'unchanged'


def table_digest(ledger, table_id):
    digest = hashlib.sha256()
    for key_hash, row_hash, copies in ledger.execute(
        'SELECT key_hash,row_hash,copies FROM rows WHERE table_id=? ORDER BY key_hash,row_hash',
        (table_id,),
    ):
        digest.update(f'{key_hash}:{row_hash}:{copies}\n'.encode())
    return digest.hexdigest()


def catalogue(connection):
    tables = {}
    with connection.cursor() as cursor:
        cursor.execute("""SELECT n.nspname,c.relname,c.relkind,c.oid
          FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
          WHERE c.relkind IN ('r','p','f') AND n.nspname !~ '^pg_'
            AND n.nspname <> 'information_schema' ORDER BY n.nspname,c.relname""")
        relations = cursor.fetchall()
        for schema, name, kind, oid in relations:
            if kind == 'f':
                raise VerificationError('Foreign tables require an explicit audit strategy')
            cursor.execute(
                """SELECT a.attname,pg_catalog.format_type(a.atttypid,a.atttypmod)
              FROM pg_catalog.pg_attribute a WHERE a.attrelid=%s AND a.attnum>0
              AND NOT a.attisdropped ORDER BY a.attnum""",
                (oid,),
            )
            columns = [list(row) for row in cursor.fetchall()]
            cursor.execute(
                """SELECT a.attname FROM pg_catalog.pg_index i
              CROSS JOIN LATERAL unnest(i.indkey) WITH ORDINALITY AS k(attnum,ord)
              JOIN pg_catalog.pg_attribute a ON a.attrelid=i.indrelid AND a.attnum=k.attnum
              WHERE i.indrelid=%s AND i.indisprimary AND k.ord<=i.indnkeyatts ORDER BY k.ord""",
                (oid,),
            )
            tables[(schema, name)] = {
                'columns': columns,
                'pk': [row[0] for row in cursor.fetchall()],
            }
    return tables


def hashed_rows(connection, schema, table, columns, primary_key):
    from psycopg import sql

    columns_sql = sql.SQL(',').join(sql.Identifier(name) for name in columns)
    row_hash = sql.SQL("encode(pg_catalog.sha256(convert_to(row_to_json(r)::text,'UTF8')),'hex')")
    if primary_key:
        pk_fields = sql.SQL(',').join(
            sql.SQL('r.{}').format(sql.Identifier(name)) for name in primary_key
        )
        key_hash = sql.SQL(
            "encode(pg_catalog.sha256(convert_to(row_to_json(k)::text,'UTF8')),'hex')"
        )
        statement = sql.SQL("""SELECT {key_hash},{row_hash} FROM
          (SELECT {columns} FROM ONLY {schema}.{table}) r
          CROSS JOIN LATERAL (SELECT {pk}) k""").format(
            key_hash=key_hash,
            row_hash=row_hash,
            columns=columns_sql,
            schema=sql.Identifier(schema),
            table=sql.Identifier(table),
            pk=pk_fields,
        )
    else:
        statement = sql.SQL("""SELECT {row_hash},{row_hash} FROM
          (SELECT {columns} FROM ONLY {schema}.{table}) r""").format(
            row_hash=row_hash,
            columns=columns_sql,
            schema=sql.Identifier(schema),
            table=sql.Identifier(table),
        )
    with connection.cursor(name='radar_migration_hashes') as cursor:
        cursor.itersize = 1000
        cursor.execute(statement)
        yield from cursor


def start_readonly(connection, allowed):
    connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
    connection.execute('SET LOCAL search_path=pg_catalog')
    connection.execute("SET LOCAL TIME ZONE 'UTC'")
    connection.execute("SET LOCAL DateStyle='ISO, YMD'")
    connection.execute('SET LOCAL extra_float_digits=3')
    connection.execute("SET LOCAL bytea_output='hex'")
    # Fail if the connected role would silently see only an RLS-filtered subset.
    # This setting does not grant bypass privileges or change any table policy.
    connection.execute('SET LOCAL row_security=off')
    name, supported = connection.execute(
        "SELECT current_database(),to_regprocedure('pg_catalog.sha256(bytea)') IS NOT NULL"
    ).fetchone()
    allow_database(name, allowed)
    if not supported:
        raise VerificationError('PostgreSQL core SHA256 is unavailable')
    return name


def capture(connection, path, allowed):
    database = start_readonly(connection, allowed)
    tables = catalogue(connection)
    ledger = new_ledger(path)
    try:
        for key, value in {
            'format': 1,
            'database': database,
            'created_at': datetime.now(UTC).isoformat(),
            'complete': False,
        }.items():
            ledger.execute('INSERT INTO metadata VALUES (?,?)', (key, json.dumps(value)))
        result, total = [], 0
        for index, ((schema, table), descriptor) in enumerate(tables.items(), start=1):
            ledger.execute(
                'INSERT INTO tables VALUES (?,?,?,?,?)',
                (
                    index,
                    schema,
                    table,
                    json.dumps(descriptor['columns']),
                    json.dumps(descriptor['pk']),
                ),
            )
            count = 0
            for key_hash, row_hash in hashed_rows(
                connection, schema, table, [c[0] for c in descriptor['columns']], descriptor['pk']
            ):
                record_hash(ledger, index, key_hash, row_hash)
                count += 1
                if count % 1000 == 0:
                    ledger.commit()
            digest = table_digest(ledger, index)
            result.append({'schema': schema, 'table': table, 'rows': count, 'sha256': digest})
            total += count
            ledger.commit()
        ledger.execute('UPDATE metadata SET value=? WHERE key=?', ('true', 'complete'))
        ledger.commit()
        aggregate = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
        return {
            'ok': True,
            'action': 'capture',
            'database': database,
            'tables': len(tables),
            'rows': total,
            'sha256': aggregate,
            'details': result,
        }
    finally:
        ledger.close()


def compare(connection, path, allowed):
    database = start_readonly(connection, allowed)
    metadata = path.lstat()
    if not stat.S_ISREG(metadata.st_mode) or stat.S_IMODE(metadata.st_mode) & 0o077:
        raise VerificationError('Snapshot must be a private regular file')
    source = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
    try:
        metadata = {
            key: json.loads(value) for key, value in source.execute('SELECT * FROM metadata')
        }
        if metadata.get('format') != 1 or metadata.get('complete') is not True:
            raise VerificationError('Snapshot is incomplete or unsupported')
        if metadata['database'] != database:
            raise VerificationError('Snapshot belongs to a different database')
        current = catalogue(connection)
        with tempfile.TemporaryDirectory(prefix='radar-verify-') as temporary:
            work = Path(temporary) / 'hashes.sqlite3'
            fd = os.open(work, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            ledger = sqlite3.connect(work)
            try:
                source.backup(ledger)
                ledger.execute('UPDATE rows SET remaining=copies')
                details = []
                old_tables = set()
                for table_id, schema, table, encoded_columns, encoded_pk in ledger.execute(
                    'SELECT * FROM tables ORDER BY id'
                ).fetchall():
                    key = (schema, table)
                    old_tables.add(key)
                    before_columns, before_pk = json.loads(encoded_columns), json.loads(encoded_pk)
                    descriptor = current.get(key)
                    old_count = ledger.execute(
                        'SELECT COALESCE(SUM(copies),0) FROM rows WHERE table_id=?', (table_id,)
                    ).fetchone()[0]
                    counts = {'unchanged': 0, 'added': 0, 'changed': 0, 'deleted': 0}
                    failure = None
                    if descriptor is None:
                        failure = 'table_removed'
                    elif any(
                        dict(descriptor['columns']).get(name) != kind
                        for name, kind in before_columns
                    ):
                        failure = 'original_column_removed_or_type_changed'
                    elif before_pk and before_pk != descriptor['pk']:
                        failure = 'original_primary_key_changed'
                    if failure:
                        counts['deleted'] = old_count
                    else:
                        for key_hash, row_hash in hashed_rows(
                            connection, schema, table, [c[0] for c in before_columns], before_pk
                        ):
                            outcome = compare_hash(
                                ledger, table_id, key_hash, row_hash, bool(before_pk)
                            )
                            counts[outcome] += 1
                            if sum(counts.values()) % 1000 == 0:
                                ledger.commit()
                        counts['deleted'] = ledger.execute(
                            'SELECT COALESCE(SUM(remaining),0) FROM rows WHERE table_id=?',
                            (table_id,),
                        ).fetchone()[0]
                    details.append(
                        {
                            'schema': schema,
                            'table': table,
                            **counts,
                            'schema_error': failure,
                            'original_sha256': table_digest(ledger, table_id),
                        }
                    )
                    ledger.commit()
                totals = {
                    name: sum(d[name] for d in details)
                    for name in ('unchanged', 'added', 'changed', 'deleted')
                }
                ok = not any(d['schema_error'] or d['changed'] or d['deleted'] for d in details)
                return {
                    'ok': ok,
                    'action': 'compare',
                    'database': database,
                    'original_tables': len(old_tables),
                    'new_tables': len(set(current) - old_tables),
                    **totals,
                    'details': details,
                }
            finally:
                ledger.close()
    finally:
        source.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('capture', 'compare'))
    parser.add_argument('--snapshot', type=Path, required=True)
    parser.add_argument('--allow-database', action='append', required=True)
    parser.add_argument('--dsn-env', default='RADAR_RELEASE_DSN')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Z_][A-Z0-9_]*', args.dsn_env):
        raise VerificationError('Use an environment variable name, not a DSN')
    dsn = os.environ.get(args.dsn_env)
    if not dsn:
        raise VerificationError('Protected DSN environment variable is missing')
    import psycopg

    path = args.snapshot.absolute()
    with psycopg.connect(dsn) as connection:
        result = (
            capture(connection, path, args.allow_database)
            if args.action == 'capture'
            else compare(connection, path, args.allow_database)
        )
    print(json.dumps(result, sort_keys=True))
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as error:
        # Never print DSNs, raw rows, driver diagnostics or query parameter values.
        print(
            json.dumps(
                {
                    'ok': False,
                    'error': type(error).__name__,
                    'sqlstate': getattr(error, 'sqlstate', None),
                }
            )
        )
        raise SystemExit(2) from None
