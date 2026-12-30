"""Probar el código de Extract y reproducciones directas sin modificar los clientes."""
from pathlib import Path
import os
import shutil

import clients as c
from common import ROOT, digest, dump, text
from stage import build


RENAME = '''use std.cli;
use std.fs;

fn Main() -> Result<(), I64> {
    let args = cli.Args();
    return fs.Rename(args[0], args[1]);
}
'''
CAPTURE = '            if not detail.IsEmpty() and detail != app.Report(issue) {'
DETAIL = '''            Print("Extract={issue} detail={detail}");
'''


def prepare(work):
    origin = work / 'G/B' / ROOT.name
    report = {}
    for case in ('rename', 'detail'):
        project = work / 'probes' / case
        source = project / ROOT.name
        shutil.copytree(origin, source)
        client = source / 'examples/consumer'
        code = client / 'main.n'
        original = code.read_text()
        assert original.count(CAPTURE) == 1
        code.write_text(RENAME if case == 'rename' else original.replace(CAPTURE, DETAIL + CAPTURE))
        if case == 'rename':
            (client / 'nexo.toml').write_text((client / 'nexo.toml').read_text().split('[dependencies]')[0])
            text('nexo', 'lock', cwd=client)
        else:
            assert code.read_text().replace(DETAIL, '') == original
        text('nexo', 'fmt', 'main.n', '--check', cwd=client)
        text('nexo', 'check', cwd=client)
        binary = project / 'exe'
        build(client, binary)
        report[case] = {path.name: digest(path) for path in (code, client / 'nexo.toml', client / 'nexo.lock',
                                                          binary, binary.with_suffix('.c'))}
        print(case, 'ok', flush=True)
    dump(work / 'probes/report/cli.json', report)


if __name__ == '__main__':
    prepare(c.b.owned(os.environ["WORK"]))
