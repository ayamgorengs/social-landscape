"""Refresh helper for the hosted social landscape dashboard.

The live index.html is the data store: it is the StatiCrypt-encrypted export
with every dataset inlined as `const DATA=...`. No plaintext data is kept in
this public repo.

  SL_PW=... python3 tools/refresh.py extract WORKDIR
      Decrypts index.html into WORKDIR/plain.html and writes one
      WORKDIR/<dataset>.json per dataset. Keep WORKDIR outside the repo.

  SL_PW=... python3 tools/refresh.py build WORKDIR "30 Nov 2026"
      Re-inlines WORKDIR/<dataset>.json into WORKDIR/plain.html, sets the
      footer date, encrypts it and overwrites index.html. Then re-decrypts
      the result and checks the row counts match.
"""
import json, os, re, shutil, subprocess, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(REPO, 'tools')
DATASETS = ['playbook', 'themes', 'benchmarks', 'sg_baseline', 'trends_2027', 'weekly_trends',
            'ranking_signals', 'hook_bank', 'report_insights', 'platform_updates', 'visual_trends']
MARK = 'const DATA='


def staticrypt(args, cwd):
    subprocess.run(['npx', '--yes', 'staticrypt@3.5.4'] + args, cwd=cwd, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def pw():
    p = os.environ.get('SL_PW')
    if not p:
        sys.exit('Set SL_PW to the dashboard password')
    return p


def decrypt(src, work):
    tmp = os.path.join(work, '_dec')
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    shutil.copy(src, os.path.join(tmp, 'plain.html'))
    shutil.copy(os.path.join(TOOLS, '.staticrypt.json'), tmp)
    staticrypt(['plain.html', '-p', pw(), '--decrypt', '-d', 'out'], tmp)
    return open(os.path.join(tmp, 'out', 'plain.html')).read()


def split(html):
    i = html.index(MARK) + len(MARK)
    data, end = json.JSONDecoder().raw_decode(html, i)
    return html[:i], data, html[end:]


def extract(work):
    os.makedirs(work, exist_ok=True)
    html = decrypt(os.path.join(REPO, 'index.html'), work)
    open(os.path.join(work, 'plain.html'), 'w').write(html)
    _, data, _ = split(html)
    for k, v in data.items():
        json.dump(v, open(os.path.join(work, k + '.json'), 'w'), ensure_ascii=False, indent=1)
    print({k: len(v) for k, v in data.items()})


def build(work, date):
    head, old, tail = split(open(os.path.join(work, 'plain.html')).read())
    data = {k: json.load(open(os.path.join(work, k + '.json'))) for k in DATASETS}
    html = head + json.dumps(data) + tail
    html, n = re.subn(r'Snapshot exported [^<]*? from', 'Snapshot exported %s from' % date, html)
    assert n == 1, 'footer not found'
    enc = os.path.join(work, '_enc')
    shutil.rmtree(enc, ignore_errors=True)
    os.makedirs(enc)
    open(os.path.join(enc, 'plain.html'), 'w').write(html)
    shutil.copy(os.path.join(TOOLS, '.staticrypt.json'), enc)
    staticrypt(['plain.html', '-p', pw(), '--short', '--remember', '30', '-d', 'out',
                '--template-title', 'Social landscape 2027'], enc)
    out = os.path.join(enc, 'out', 'plain.html')
    _, check, _ = split(decrypt(out, work))
    assert {k: len(v) for k, v in check.items()} == {k: len(v) for k, v in data.items()}
    shutil.copy(out, os.path.join(REPO, 'index.html'))
    print('built', {k: len(v) for k, v in data.items()})


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'extract':
        extract(sys.argv[2])
    elif cmd == 'build':
        build(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
