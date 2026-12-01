"""Create a review-only ZIP from the exact approved source list; never publish."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path
from audit_release import ROOT, audit, git


def package(destination):
    destination=Path(destination).resolve()
    if destination.is_relative_to(ROOT):
        raise ValueError('Save the archive outside the candidate repository')
    if destination.exists():
        raise ValueError('Refusing to overwrite an existing review archive')
    result=audit(ROOT)
    if result['status']!='PASS':
        raise ValueError('Release audit requires review; no archive was created')
    names=[n.decode('utf-8') for n in git(ROOT,'ls-files','-z').stdout.split(b'\0') if n]
    approved={line.strip() for line in (ROOT/'RELEASE_FILES.txt').read_text(encoding='utf-8').splitlines()
              if line.strip() and not line.startswith('#')}
    if set(names)!=approved:
        raise ValueError('The Git index and approved file list differ')
    destination.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(destination,'x',zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(names):
            archive.write(ROOT/name,'Deutsch_A1_Daily_public_candidate/'+name)
    return {'files':len(names),'bytes':destination.stat().st_size,
            'sha256':hashlib.sha256(destination.read_bytes()).hexdigest()}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path)
    print(json.dumps(package(parser.parse_args().destination),indent=2))
