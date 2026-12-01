"""SQLite source of truth, optimistic concurrency and lossless legacy imports."""
import copy
import hashlib
import json
import sqlite3
from contextlib import closing
from database import DB_PATH, init_db
from config import CONTENT_PACK_ID

KEY = 'deutsch-a1-daily-public-demo-v1'
MAPS = ('days', 'known', 'memorized', 'drafts', 'checks', 'answers', 'wrong',
        'actualSeconds', 'activity', 'reviews', 'attempts', 'scores', 'settings')


def validate_state(state):
    if not isinstance(state, dict):
        raise ValueError('学习记录必须是对象')
    if state.get('contentPackId') != CONTENT_PACK_ID:
        raise ValueError('记录不属于公开演示题库，已拒绝导入；请在个人学习版保留原记录')
    if any(not isinstance(state.get(k), dict) for k in MAPS[:7]):
        raise ValueError('学习记录缺少必要字段')
    if any(k in state and not isinstance(state[k], dict) for k in MAPS):
        raise ValueError('学习记录字段格式错误')
    if type(state.get('minutes')) is not int or state['minutes'] not in (15, 30, 45):
        raise ValueError('每日目标只能是15、30或45分钟')
    if type(state.get('day')) is not int or not 0 <= state['day'] < 28:
        raise ValueError('学习计划日期必须在1到28天内')
    def check(value, depth=0):
        if depth > 12:
            raise ValueError('记录嵌套过深')
        if isinstance(value, dict):
            for k, v in value.items():
                if not isinstance(k, str) or k in ('__proto__', 'prototype', 'constructor'):
                    raise ValueError('记录包含无效字段')
                check(v, depth+1)
        elif isinstance(value, list):
            for v in value:
                check(v, depth+1)
        elif value is not None and type(value) not in (str, int, float, bool):
            raise ValueError('记录包含不支持的数据类型')
    check(state)
    if len(json.dumps(state, ensure_ascii=False).encode('utf-8')) > 1_800_000:
        raise ValueError('学习记录超过1.8MB，请先导出备份并整理历史记录')
    for sessions in state.get('actualSeconds', {}).values():
        if not isinstance(sessions, dict) or any(type(v) is not int or v < 0 for v in sessions.values()):
            raise ValueError('实际计时格式错误')


def _read(conn):
    row = conn.execute('SELECT value FROM app_state WHERE key=?', (KEY,)).fetchone()
    result = json.loads(row[0]) if row else {'revision': 0, 'state': None}
    server = conn.execute("SELECT value FROM app_state WHERE key='server-id'").fetchone()
    return {**result, 'serverId': server[0] if server else None}


def read_state():
    with closing(sqlite3.connect(DB_PATH, timeout=10)) as conn:
        return _read(conn)


def _store(conn, current, state, reason):
    if current['state'] is not None:
        conn.execute('INSERT INTO state_history(revision,state,reason) VALUES (?,?,?)',
                     (current['revision'], json.dumps(current['state'], ensure_ascii=False), reason))
    result = {'revision': current['revision'] + 1, 'state': state}
    conn.execute('INSERT INTO app_state(key,value) VALUES (?,?) '
                 'ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                 (KEY, json.dumps(result, ensure_ascii=False)))
    return {**result, 'serverId': current['serverId']}


def write_state(revision, state):
    validate_state(state)
    with closing(sqlite3.connect(DB_PATH, timeout=10)) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        current = _read(conn)
        if revision != current['revision']:
            return None
        if state == current['state']:
            return current
        return _store(conn, current, state, 'autosave')


def import_legacy(state):
    """Import missing fields; archive original values, including conflicting drafts."""
    validate_state(state)
    encoded = json.dumps(state, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    fingerprint = hashlib.sha256(encoded.encode()).hexdigest()
    with closing(sqlite3.connect(DB_PATH, timeout=10)) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        current = _read(conn)
        previous = conn.execute('SELECT skipped_fields FROM browser_imports WHERE fingerprint=?',
                                (fingerprint,)).fetchone()
        if previous:
            return {**current, 'alreadyImported': True, 'skippedFields': previous[0]}
        merged = copy.deepcopy(current['state']) if current['state'] is not None else copy.deepcopy(state)
        skipped = 0
        def fill(target, source):
            nonlocal skipped
            for k, value in source.items():
                if k not in target:
                    target[k] = copy.deepcopy(value)
                elif isinstance(value, dict) and isinstance(target[k], dict):
                    fill(target[k], value)
                elif target[k] != value:
                    skipped += 1
        if current['state'] is not None:
            for key in MAPS:
                if key in state:
                    merged.setdefault(key, {})
                    fill(merged[key], state[key])
        validate_state(merged)
        conn.execute('INSERT INTO browser_imports(fingerprint,original_state,skipped_fields) VALUES (?,?,?)',
                     (fingerprint, encoded, skipped))
        result = _store(conn, current, merged, 'legacy-import') if merged != current['state'] else current
        return {**result, 'alreadyImported': False, 'skippedFields': skipped}
