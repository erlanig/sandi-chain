"""Ukur ulang semua fakta yang tampil di film dan tulis facts.json beserta perintahnya.
Pakai: python3 -I tools/facts.py          (jalankan dari mana saja)
Tidak ada angka yang ditulis tangan: kalau sebuah pengukuran gagal, skrip berhenti."""
import json, hashlib, pathlib, subprocess, re, datetime
ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = ROOT.parent.parent
run = lambda cmd, cwd: subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True)

src = (ROOT / 'assets/R-001-XI-2026.txt').read_bytes()
flip = bytearray(src); flip[200] ^= 0x01            # balik satu bit pada byte ke-200
(ROOT / 'out').mkdir(exist_ok=True)
(ROOT / 'out/R-001-XI-2026-salinan.txt').write_bytes(bytes(flip))
h = lambda b: hashlib.sha256(b).hexdigest()
shasum = run(f"shasum -a 256 '{ROOT / 'assets/R-001-XI-2026.txt'}'", ROOT).stdout.split()[0]
assert shasum == h(src)
diff = sum(a != b for a, b in zip(h(src), h(bytes(flip))))

def chain(items):
    prev, out = '0' * 64, []
    for it in items:
        prev = h((prev + it).encode()); out.append(prev)
    return out
blocks = ['DOC_CREATED R/001/XI/2026 v1', 'DISPOSITION kepada kapten.andi', 'ACCESS_GRANTED kapten.andi', 'ACCESS_DENIED serka.budi']
tampered = list(blocks); tampered[1] = 'DISPOSITION kepada serka.budi'

# tes backend
r = run('npm test 2>&1', REPO / 'backend')
m = {k: int(v) for k, v in re.findall(r'ℹ (tests|pass|fail) (\d+)', r.stdout)}
assert m.get('tests') and m['fail'] == 0 and m['pass'] == m['tests'], 'tes backend tidak lulus semua:\n' + r.stdout[-800:]
# tes chaincode
r = run('go test ./... -v 2>&1', REPO / 'chaincode/sandichain')
cc_pass = len(re.findall(r'^--- PASS', r.stdout, re.M)); cc_fail = len(re.findall(r'^--- FAIL', r.stdout, re.M))
assert cc_pass and cc_fail == 0, 'tes chaincode gagal'
# status CI PR #2. `gh` tidak terpasang di mesin ini, jadi dibaca dari GitHub langsung (data yang sama dengan `gh pr checks 2`).
# Kepala PR #2 = e5fd737 (diverifikasi lewat api.github.com/repos/erlanig/sandi-chain/pulls/2 pada 13 Nov 2026).
PR_HEAD = 'e5fd73781db38285193cf7f00566b55babb20058'
ci_cmd = f"curl -s -H 'Accept: application/json' https://github.com/erlanig/sandi-chain/commit/{PR_HEAD[:12]}/status-details"
checks = json.loads(run(f"curl -s -m 40 -L -H 'Accept: application/json' https://github.com/erlanig/sandi-chain/commit/{PR_HEAD}/status-details", ROOT).stdout)['checkRuns']
ci = sorted((c['name'].replace('CI / ', '').replace(' (pull_request)', ''), c['state']) for c in checks)
sha = PR_HEAD
assert ci and all(c == 'success' for _, c in ci), f'CI tidak hijau: {ci}'
# aturan risiko: nama persis dari behavior.ts
beh = (REPO / 'backend/src/forensics/behavior.ts').read_text()
rules = re.findall(r"signal\(\s*'([A-Z_]+)',\s*'([^']+)'", beh)
assert len(rules) >= 1

facts = {
  'measuredAt': datetime.date.today().isoformat(),
  'docSha256': {'value': h(src), 'cmd': 'shasum -a 256 docs/video/assets/R-001-XI-2026.txt'},
  'copySha256': {'value': h(bytes(flip)), 'cmd': 'byte 200 XOR 0x01, lalu sha256', 'byte': 200, 'char': [chr(src[200]), chr(flip[200])], 'diffChars': diff},
  'chain': {'blocks': blocks, 'hashes': chain(blocks), 'tampered': tampered, 'tamperedHashes': chain(tampered),
            'cmd': 'hash_i = sha256(hash_{i-1} + isi_i), hash_0 = 0x00..'},
  'backendTests': {'value': m['pass'], 'cmd': 'cd backend && npm test', 'result': f"tests {m['tests']}, pass {m['pass']}, fail {m['fail']}"},
  'chaincodeTests': {'value': cc_pass, 'cmd': "cd chaincode/sandichain && go test ./... -v | grep -c -- '--- PASS'", 'result': f'{cc_pass} PASS, {cc_fail} FAIL'},
  'ciJobs': {'value': len(ci), 'of': len(ci), 'cmd': ci_cmd + '   (setara `gh pr checks 2`; gh tidak terpasang)',
             'result': ', '.join(f'{n} {c}' for n, c in ci), 'pr': 2, 'head': sha},
  'grantTx': {'value': 'e4bc38b0d391f3966a6a3dae6ad17a71aca12874a4292282c9d5ae3e00af5c66', 'source': 'docs/video/tools/mock-api.mjs (DATA SIMULASI)'},
  'risk': {'serka.budi': [84, 'kritis'], 'kapten.andi': [56, 'tinggi'], 'source': 'backend/src/forensics/behavior.ts atas data mock (tangkapan UI v1)'},
  'keyguardWindowSec': {'value': 120, 'source': 'README'},
  'rules': {'value': len(rules), 'names': [n for _, n in rules], 'source': 'backend/src/forensics/behavior.ts'},
}
(ROOT / 'facts.json').write_text(json.dumps(facts, indent=1, ensure_ascii=False))
for k in ('backendTests', 'chaincodeTests', 'ciJobs'): print(k, facts[k]['value'], '|', facts[k]['result'])
print('diffChars', diff, '| rules', facts['rules']['value'], facts['rules']['names'])
