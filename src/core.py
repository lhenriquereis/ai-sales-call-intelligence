"""Offline extraction, review and CRM simulation. No external API calls."""
import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone

FIELDS = {
    'buying_signals': 'Buying signals', 'objections': 'Objections',
    'competitors': 'Competitors', 'decision_timeline': 'Decision timeline',
    'next_steps': 'Next steps', 'qualification_details': 'Qualification details',
}
# Deliberately conservative demo rules: only explicit client statements qualify.
PATTERNS = {
    'buying_signals': r'(?:we are ready to|we want to|we would like to)\s+(.+)',
    'objections': r'(?:our main concern is|our blocker is)\s+(.+)',
    'competitors': r'(?:we are also evaluating|we are comparing you with)\s+(.+)',
    'decision_timeline': r'(?:we plan to decide by|our decision deadline is)\s+(.+)',
    'next_steps': r'(?:the next step is|please send us)\s+(.+)',
    'qualification_details': r'(?:our budget is|our approval process requires)\s+(.+)',
}


def canonical(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def validate_transcript(transcript):
    if not isinstance(transcript, str) or not transcript.strip() or len(transcript) > 30000:
        raise ValueError('Transcript must contain 1–30,000 characters.')


def extract(transcript):
    """Deterministic stand-in for Claude, not an LLM or a real Gong integration."""
    validate_transcript(transcript)
    candidates = {}
    for line in transcript.splitlines():
        if not line.lower().startswith('customer:'):
            continue
        utterance = line.split(':', 1)[1].strip()
        for field, pattern in PATTERNS.items():
            match = re.fullmatch(pattern, utterance.rstrip('.'), flags=re.I)
            if match and match[1].strip():
                candidate = {'value': match[1].strip(), 'evidence': line.strip()}
                candidates.setdefault(field, []).append(candidate)
    # Conflicting explicit statements are omitted, not silently resolved.
    return {field: items[0] for field, items in candidates.items()
            if len({item['value'].casefold() for item in items}) == 1}


def validate_proposal(transcript, proposal):
    validate_transcript(transcript)
    if not isinstance(proposal, dict) or not set(proposal) <= set(FIELDS):
        raise ValueError('Unsupported CRM property.')
    for item in proposal.values():
        if not isinstance(item, dict) or set(item) != {'value', 'evidence'}:
            raise ValueError('Expected value and evidence.')
        value, evidence = item['value'], item['evidence']
        if not isinstance(value, str) or not value.strip() or len(value) > 500:
            raise ValueError('Invalid field value.')
        if (not isinstance(evidence, str) or not evidence.strip()
                or evidence not in {line.strip() for line in transcript.splitlines()}
                or not evidence.lower().startswith('customer:')):
            raise ValueError('Evidence must be a verbatim customer statement.')
    return proposal


def utc_now():
    return datetime.now(timezone.utc).isoformat()


class Workflow:
    """SQLite workflow. Actor labels are simulated, not real authentication."""
    def __init__(self, path=':memory:'):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS deals(id TEXT PRIMARY KEY, data TEXT NOT NULL, version INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS calls(id TEXT PRIMARY KEY, deal_id TEXT NOT NULL, transcript TEXT NOT NULL,
                fingerprint TEXT NOT NULL, proposal TEXT NOT NULL, status TEXT NOT NULL,
                base_version INTEGER NOT NULL, base_data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT, call_id TEXT NOT NULL,
                action TEXT NOT NULL, actor TEXT NOT NULL, detail TEXT NOT NULL, at TEXT NOT NULL);
        ''')

    def close(self):
        self.db.close()

    def seed_deal(self, deal_id, data=None):
        data = {} if data is None else data
        if not isinstance(data, dict) or not set(data) <= set(FIELDS) or any(not isinstance(v, str) for v in data.values()):
            raise ValueError('Invalid CRM properties.')
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO deals VALUES (?, ?, 0)', (deal_id, canonical(data)))

    def deal(self, deal_id):
        row = self.db.execute('SELECT * FROM deals WHERE id=?', (deal_id,)).fetchone()
        if row is None:
            raise ValueError('Unknown CRM deal.')
        return {'id': row['id'], 'data': json.loads(row['data']), 'version': row['version']}

    def call(self, call_id):
        row = self.db.execute('SELECT * FROM calls WHERE id=?', (call_id,)).fetchone()
        if row is None:
            raise ValueError('Unknown call.')
        result = dict(row)
        for name in ('proposal', 'base_data'):
            result[name] = json.loads(result[name])
        return result

    def _event(self, call_id, action, actor, detail):
        self.db.execute('INSERT INTO audit(call_id,action,actor,detail,at) VALUES (?,?,?,?,?)',
                        (call_id, action, actor, canonical(detail), utc_now()))

    def audit(self):
        return [dict(row) | {'detail': json.loads(row['detail'])}
                for row in self.db.execute('SELECT * FROM audit ORDER BY seq')]

    def ingest(self, call_id, deal_id, transcript, proposal=None):
        validate_transcript(transcript)
        if not all(isinstance(x, str) and x.strip() and len(x) <= 100 for x in (call_id, deal_id)):
            raise ValueError('Invalid call or deal ID.')
        fingerprint = hashlib.sha256(canonical([deal_id, transcript]).encode()).hexdigest()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            prior = self.db.execute('SELECT fingerprint FROM calls WHERE id=?', (call_id,)).fetchone()
            if prior:
                if prior['fingerprint'] != fingerprint:
                    raise ValueError('Call ID already exists with different content.')
                return self.call(call_id)
            deal = self.deal(deal_id)
            supplied = proposal is not None
            proposal = validate_proposal(transcript, extract(transcript) if proposal is None else proposal)
            status = 'PENDING_REVIEW' if proposal else 'NO_SUGGESTIONS'
            self.db.execute('INSERT INTO calls VALUES (?,?,?,?,?,?,?,?)',
                            (call_id, deal_id, transcript, fingerprint, canonical(proposal), status,
                             deal['version'], canonical(deal['data'])))
            self._event(call_id, 'CALL_INGESTED', 'gong_simulator', {'deal_id': deal_id})
            self._event(call_id, status, 'extractor', {'fields': sorted(proposal), 'source': 'provided_payload' if supplied else 'offline_rules'})
        return self.call(call_id)

    def review(self, call_id, actor, action, changes=None, reason=''):
        """Atomic approval/rejection; optimistic lock protects newer CRM changes."""
        if not isinstance(actor, str) or not actor.strip() or action not in ('approve', 'reject'):
            raise ValueError('Reviewer and valid action required.')
        if not isinstance(reason, str) or len(reason) > 1000:
            raise ValueError('Invalid review reason.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            call = self.call(call_id)
            if call['status'] != 'PENDING_REVIEW':
                raise ValueError('Call is not awaiting review; no changes applied.')
            if action == 'reject':
                self.db.execute("UPDATE calls SET status='REJECTED' WHERE id=?", (call_id,))
                self._event(call_id, 'REJECTED', actor, {'reason': reason})
                return self.call(call_id)
            changes = changes if changes is not None else {k:v['value'] for k,v in call['proposal'].items()}
            if not isinstance(changes, dict) or not changes or not set(changes) <= set(call['proposal']):
                raise ValueError('Select at least one suggested field; no new fields allowed.')
            if any(not isinstance(v, str) or not v.strip() or len(v)>500 for v in changes.values()):
                raise ValueError('Invalid reviewed value.')
            if any(v != call['proposal'][k]['value'] for k,v in changes.items()) and not reason.strip():
                raise ValueError('Explain any correction in the review reason.')
            deal = self.deal(call['deal_id'])
            if deal['version'] != call['base_version']:
                raise ValueError('CRM changed since extraction. Reject and ingest a new review; no update applied.')
            after = deal['data'] | changes
            updated = self.db.execute('UPDATE deals SET data=?,version=version+1 WHERE id=? AND version=?',
                                      (canonical(after), deal['id'], deal['version']))
            if updated.rowcount != 1:
                raise ValueError('CRM version conflict.')
            self.db.execute("UPDATE calls SET status='APPLIED' WHERE id=?", (call_id,))
            self._event(call_id, 'APPROVED_AND_APPLIED', actor, {'reason': reason, 'before': deal['data'], 'after': after,
                'changed_fields': sorted(changes), 'version': deal['version']+1})
        return self.call(call_id)
