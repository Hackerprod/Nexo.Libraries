"""Recalcular el dictamen de O con la identidad y las herramientas de cada revisión."""
import argparse
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

import seal

ROOT = Path.cwd()
TOOLS = Path(__file__).resolve().parent
BANK = 'eac86ce638547c506bbd1c55633185b41cb501ab'
PRODUCT = '21d076782fa7366942353c1609618c8b67202fbd'
BASE = ROOT/'bench/migration/results-c'


def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT.parent)


def run(script,*args,cwd=ROOT,env=None):
    return subprocess.run([sys.executable,'-B',script,*args],cwd=cwd,env=env,check=True)


def archived(root,report,owner,support):
    state=json.loads((report/'decision.json').read_text())
    assert state['owner']==owner
    assert json.loads((report/'system.json').read_text())['product']==PRODUCT
    if owner=='C':
        assert len(state['blocks'])==4
    elif owner=='D':
        assert len(json.loads((report/'A/history/log.json').read_text()))==7
    env=dict(os.environ,GIT_DIR=git('rev-parse','--absolute-git-dir').decode().strip(),GIT_WORK_TREE=str(root.parent))
    for check in (True,False):
        tool='bench/'+('test_' if check else '')+'verify_migration.py'
        p=subprocess.run([sys.executable,'-B',tool,report,'--owner',owner],cwd=root,env=env,capture_output=True)
        if check:
            assert p.returncode==0 and not p.stderr, (owner,p.stderr)
            assert p.stdout == (support/('negatives-'+owner.lower()+'.txt')).read_bytes()
            assert '27 alteraciones rechazadas' in p.stdout.decode()
        else:
            key='c' if owner=='C' else 'read'
            assert p.returncode==int(bool(state['blocks'])), (owner,p.returncode,p.stderr)
            assert (json.loads(p.stdout)==state and p.stdout==(support/('verdict-'+key+'.json')).read_bytes())
            assert p.stderr==(support/('status-'+key+'.txt')).read_bytes()
            if p.returncode:
                assert p.stderr.decode().strip()=='FAIL por exceso de tiempo repetido'
            if owner=='D':
                for name,body in [('verdict-write.json',p.stdout),('status-write.txt',p.stderr)]:
                    assert (support/name).read_bytes()==body
                for step in ('write','read'):
                    assert int((support/('status-'+step+'.code')).read_text())==p.returncode
    print(owner,len(state['blocks']),'bloqueos en la comparación de compiladores',flush=True)


def verify(report,support):
    seal.validate(support,'O')
    with tempfile.TemporaryDirectory() as tmp:
        data=git('archive',BANK,'--',ROOT.name)
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            tar.extractall(tmp,filter='data')
        root=Path(tmp)/ROOT.name
        assert (BASE/'SHA256SUMS').read_bytes()==(root/'bench/migration/results-c/SHA256SUMS').read_bytes()
        archived(root,BASE,'C',support)
        archived(root,report,'D',support)
    run(TOOLS/'controls.py',report,support,'O','--check')
    run(TOOLS/'diagnosis.py',report,support/'diagnosis')
    run(TOOLS/'memory.py',report,support/'memory')
    run(TOOLS/'tables.py','O',BASE,report,support/'contrast')
    run(TOOLS/'explain_o.py',report,support)
    print('Relectura íntegra de O. Consultar los bloqueos conservados en cada dictamen.')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Se necesitan aserciones')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',type=Path,default=ROOT/'bench/migration/results-d')
    p.add_argument('--support',type=Path,default=TOOLS/'original')
    args=p.parse_args()
    verify(args.report.resolve(),args.support.resolve())
