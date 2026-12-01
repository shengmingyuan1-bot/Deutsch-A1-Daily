"""Read-only release gate: inspect Git candidates and all local Git blob objects.

No network calls, no secret values in output, no history rewriting or file deletion.
Run from any directory: python tools/audit_release.py [--root PATH]
"""
import argparse
import getpass
import ipaddress
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = {
    'private-key': re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'),
    'openai-style-key': re.compile(r'\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}'),
    'github-token': re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{35,})'),
    'aws-access-key': re.compile(r'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
    'google-api-key': re.compile(r'\bAIza[A-Za-z0-9_-]{30,}'),
    'credential-in-url': re.compile(r'https?://[^\s/@:]+:[^\s/@]+@'),
    'database-credential-url': re.compile(r'''(?i)\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://[^\s/@:'"]+:[^\s/@'"]+@'''),
    'windows-user-path': re.compile(r'(?i)\b[A-Z]:[\\/](?:Users|Documents and Settings)[\\/][^\s\\/]+'),
    'absolute-windows-path': re.compile(r'(?i)\b[A-Z]:\\[A-Za-z0-9_\u4e00-\u9fff][^\r\n"<>|]*'),
    'unix-user-path': re.compile(r'/(?:Users|home)/[A-Za-z0-9_.-]+/'),
    'assigned-secret': re.compile(r'''(?im)(?:^|[{,])\s*["']?(?:api[_-]?key|access[_-]?token|password|client[_-]?secret)["']?\s*[:=]\s*["']([^\s"']{12,})["']'''),
}
IPV4 = re.compile(r'(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])')
EXAMPLE_NETS = tuple(ipaddress.ip_network(n) for n in ('192.0.2.0/24','198.51.100.0/24','203.0.113.0/24'))
PRIVATE_PARTS = {'data','audio_cache','models','logs','exports','personal','local','.idea','.vscode','.venv','venv','env','envs','__pycache__','.aws','.ssh'}
PRIVATE_SUFFIXES = {'.db','.sqlite','.sqlite3','.mp3','.wav','.m4a','.ogg','.flac','.aac','.opus','.wma','.onnx','.safetensors','.pt','.pth','.pem','.key','.p12','.pfx','.pyc','.log','.pid','.zip','.7z','.tar','.gz','.bak','.orig'}


def git(root, *args, data=None, check=True):
    result = subprocess.run(['git','-C',str(root),*args],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if check and result.returncode:
        raise RuntimeError('Git check failed: '+args[0]+'. Initialize/check this repository first.')
    return result


def private_path(name):
    path=Path(name)
    parts=[p.lower() for p in path.parts]
    if any(p in PRIVATE_PARTS or p.startswith('backup') for p in parts):return True
    lower=path.name.lower()
    return (path.suffix.lower() in PRIVATE_SUFFIXES or lower.endswith('.onnx.json') or lower.startswith('upgrade_') or
            (lower.startswith('.env') and lower!='.env.example') or
            bool(re.search(r'\.(?:db|sqlite|sqlite3)-(?:wal|shm|journal)$',lower)) or
            bool(re.search(r'(?:credentials|service-account|secrets).*\.json$',lower)) or
            bool(re.fullmatch(r'(?:api[_-]?keys?|token)\.(?:json|txt|ya?ml|toml)',lower)) or
            bool(re.fullmatch(r'deutsch-a1-.*\.json',lower)) or
            lower.startswith(('study_export','study_backup','learning_records')))


def inspect_bytes(data, location, check_owner=True):
    findings=[]
    if data.startswith(b'SQLite format 3\0'):
        return [{'location':location,'kind':'sqlite-content','line':1}]
    if data.startswith(b'ID3'):
        return [{'location':location,'kind':'audio-content','line':1}]
    if b'\0' in data[:4096]:return findings
    text=data.decode('utf-8-sig',errors='replace')
    if re.search(r'data:audio/[^;,\s]+(?:;[^,\s]*)?;base64,',text,re.I):
        findings.append({'location':location,'kind':'embedded-audio','line':1})
    try:
        value=json.loads(text)
        study=value.get('state',value) if isinstance(value,dict) else None
        if isinstance(study,dict) and {'days','known','drafts'}.issubset(study):
            findings.append({'location':location,'kind':'study-record-export','line':1})
    except (ValueError,TypeError):
        pass
    for kind,pattern in PATTERNS.items():
        for match in pattern.finditer(text):
            if kind=='assigned-secret' and match.group(1).lower() in ('your-api-key-here','replace-me-before-use','example-placeholder'):
                continue
            findings.append({'location':location,'kind':kind,'line':text.count('\n',0,match.start())+1})
    for match in IPV4.finditer(text):
        try:address=ipaddress.ip_address(match.group())
        except ValueError:continue
        if address.is_private and not address.is_loopback and not address.is_unspecified and not any(address in net for net in EXAMPLE_NETS):
            findings.append({'location':location,'kind':'private-network-address','line':text.count('\n',0,match.start())+1})
    if check_owner:
        # A local account name is never written to the public audit report.
        owner=getpass.getuser()
        if len(owner)>=5:
            for match in re.finditer(r'(?i)(?<![\w-])'+re.escape(owner)+r'(?![\w-])',text):
                findings.append({'location':location,'kind':'local-account-name','line':text.count('\n',0,match.start())+1})
    return findings


def audit(root):
    root=Path(root).resolve()
    top=Path(git(root,'rev-parse','--show-toplevel').stdout.decode().strip()).resolve()
    if top!=root:raise RuntimeError('Use the exact project Git root; an ancestor repository is not accepted.')
    indexed=git(root,'ls-files','-z').stdout.split(b'\0')
    untracked=git(root,'ls-files','--others','--exclude-standard','-z').stdout.split(b'\0')
    names=sorted({n.decode('utf-8') for n in indexed+untracked if n})
    findings=[]
    manifest=root/'RELEASE_FILES.txt'
    if manifest.is_file():
        approved={line.strip() for line in manifest.read_text(encoding='utf-8').splitlines()
                  if line.strip() and not line.startswith('#')}
        for name in sorted(set(names)-approved):
            findings.append({'location':name,'kind':'outside-approved-release-list','line':0})
        for name in sorted(approved-set(names)):
            findings.append({'location':name,'kind':'approved-file-missing-or-ignored','line':0})
    for name in names:
        if private_path(name):findings.append({'location':name,'kind':'private-runtime-path','line':0})
        path=root/name
        if path.is_symlink():
            findings.append({'location':name,'kind':'symlink-needs-review','line':0});continue
        if path.is_file():
            findings+=inspect_bytes(path.read_bytes(),name,check_owner=not name.startswith('third_party/'))
    # Inspect index/history/dangling objects, even if a sensitive file is now ignored.
    objects=git(root,'cat-file','--batch-all-objects','--batch-check=%(objectname) %(objecttype)').stdout.decode().splitlines()
    blobs=[line.split()[0] for line in objects if line.endswith(' blob')]
    for oid in blobs:
        data=git(root,'cat-file','blob',oid).stdout
        findings+=inspect_bytes(data,'git-blob:'+oid[:12],check_owner=False)
    commits=set(git(root,'rev-list','--all','--reflog').stdout.decode().splitlines())
    accessible_commits=commits|{line.split()[0] for line in objects if line.endswith(' commit')}
    for commit in accessible_commits:
        paths=git(root,'ls-tree','-r','--name-only','-z',commit).stdout.split(b'\0')
        for raw in paths:
            if raw and private_path(raw.decode('utf-8')):
                findings.append({'location':'commit:'+commit[:12]+'/'+raw.decode('utf-8'),'kind':'private-path-in-history','line':0})
        identity=git(root,'show','-s','--format=%ae%n%ce',commit).stdout.decode(errors='replace').splitlines()
        for email in set(identity):
            if email and email != 'noreply@github.com' and not email.endswith(('@users.noreply.github.com','@example.invalid','@example.test')):
                findings.append({'location':'commit:'+commit[:12],'kind':'author-email-needs-review','line':0})
    # Do not print configured remote URLs: they may themselves contain credentials.
    remotes=git(root,'remote','-v').stdout.decode(errors='replace')
    if PATTERNS['credential-in-url'].search(remotes):
        findings.append({'location':'git-config','kind':'credential-in-remote-url','line':0})
    return {'candidateFiles':len(names),'gitBlobObjects':len(blobs),'reachableCommits':len(commits),
            'accessibleCommitObjects':len(accessible_commits),
            'remoteConfigured':bool(remotes.strip()),'findings':findings,
            'status':'PASS' if not findings else 'REVIEW_REQUIRED',
            'limits':'Pattern scan only; no proof of absence of all private data or content-rights clearance.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=ROOT)
    args=parser.parse_args()
    try:result=audit(args.root)
    except (RuntimeError,OSError) as error:
        print(json.dumps({'status':'ERROR','error':str(error)}));return 2
    print(json.dumps(result,ensure_ascii=True,indent=2))
    return 0 if result['status']=='PASS' else 1


if __name__=='__main__':raise SystemExit(main())
