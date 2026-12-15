"""Run the A+B+C pipeline over every plain (<5 deg) unit in Kerala: jobs of 12 units, 10 jobs at a time, via the dashboard API.
Skips units that already have a finished run with Branch C. Re-queues a failed job once."""
import csv, json, os, time, urllib.request
K = '/Users/karan/Desktop/Kerala'; RUNS = f'{K}/dashboard/backend/runs'; API = 'http://localhost:8800/api'
JOB = 12
PAR = {'syltihe': 6, 'my-first-project': 5, 'chm-chhelu': 3, 'kerala-buildup': 3}   # restricted projects get fewer jobs
plain = [r for r in csv.DictReader(open(f'{K}/pan_kerala/kerala_villages_terrain.csv')) if r['terrain'] == 'plain']
idx = json.load(open(f'{RUNS}/index.json')) if os.path.exists(f'{RUNS}/index.json') else {}
done = {c for c, j in idx.items() if os.path.exists(f'{RUNS}/{j}/bare_patches.geojson')}
todo = sorted({int(r['village_code']) for r in plain if r['village_code'] not in done}, key=lambda c: c)
plain_sorted = [int(r['village_code']) for r in sorted(plain, key=lambda r: (r['district'], r['taluk']))]
todo = [c for c in dict.fromkeys(plain_sorted) if c in set(todo)]   # district order, unique
batches = [todo[i:i + JOB] for i in range(0, len(todo), JOB)]
def call(path, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None, headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=60))


print(f'plain units {len(set(plain_sorted))} | already done {len(set(plain_sorted)) - len(todo)} | to run {len(todo)} in {len(batches)} jobs', flush=True)


def call(path, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None, headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=60))


running, retried, finished, failed = {}, set(), 0, []
# adopt jobs already running on the server (started by the previous driver)
busy = set()
for j in call('/jobs'):
    if j['status'] in ('running', 'queued'):
        running[j['id']] = (j['codes'], 0, j.get('gee_key') or 'chm-chhelu'); busy |= set(j['codes'])
todo = [c for c in todo if c not in busy]
batches = [todo[i:i + JOB] for i in range(0, len(todo), JOB)]
print('adopted running jobs', len(running), '| new jobs', len(batches), flush=True)
queue = [(b, 0) for b in batches]
while queue or running:
    for key, cap in PAR.items():
        while queue and sum(1 for v in running.values() if v[2] == key) < cap:
            b, tries = queue.pop(0)
            j = call('/run', {'codes': b, 'cutoff': 0.48, 'gee_key': key})
            running[j['job']] = (b, tries, key)
    time.sleep(30)
    for jid in list(running):
        try:
            st = call(f'/jobs/{jid}')['status']
        except Exception:
            continue
        if st in ('done', 'error', 'failed'):
            b, tries, key = running.pop(jid)
            if st == 'done':
                finished += 1
            elif tries < 3:
                queue.append((b, tries + 1)); time.sleep(60)
            else:
                failed.append(jid)
            print(time.strftime('%H:%M'), jid, key, st, f'| jobs done {finished}/{len(batches)} | running {len(running)} | queued {len(queue)}', flush=True)
print('ALL DONE; failed jobs:', failed, flush=True)
