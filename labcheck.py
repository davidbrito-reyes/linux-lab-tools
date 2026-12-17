#!/usr/bin/env python3
"""Read-only local Linux health checks. No hostnames, addresses or identifiers in output."""
import argparse, datetime, ipaddress, json, os, re, shutil, subprocess, sys
from pathlib import Path
COUNTERS = ('rx_errors','tx_errors','rx_dropped','tx_dropped','rx_crc_errors','collisions')
PRIVATE = tuple(ipaddress.ip_network(n) for n in ('192.168.0.0/16','172.16.0.0/12','10.0.0.0/8'))

def read(path):
    try: return Path(path).read_text().strip()
    except (OSError,UnicodeError): return None

def number(path):
    try: return int(read(path))
    except (TypeError,ValueError): return None

def call(cmd, seconds=5):
    try:
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           timeout=seconds,env=dict(os.environ,LC_ALL='C'))
        return r.stdout if r.returncode in (0,1) else ''
    except (OSError,subprocess.TimeoutExpired): return ''

def route():
    try:
        routes=json.loads(call(['ip','-j','-4','route','show','default']))
        if len(routes)!=1: return None,None
        return routes[0].get('dev'),routes[0].get('gateway')
    except (ValueError,TypeError,AttributeError,KeyError): return None,None

def allowed_gateway(addr):
    try: a=ipaddress.IPv4Address(addr)
    except ValueError: return False
    return any(a in n for n in PRIVATE)

def ping_local(addr):
    if not allowed_gateway(addr): return {'status':'skipped'}
    result=call(['ping','-4','-n','-c','10','-i','0.5','-W','1','-w','12',addr],15)
    match=re.search(r'([\d.]+)% packet loss',result)
    avg=re.search(r'= [\d.]+/([\d.]+)/',result)
    if not match: return {'status':'unavailable'}
    return {'status':'measured','loss_pct':float(match[1]),'mean_ms':float(avg[1]) if avg else None}

def netdata(folder,primary):
    speed=number(folder/'speed')
    return {'interface':folder.name,'default':primary,'state':read(folder/'operstate'),
            'mbps':speed if speed and 0<speed<4294967295 else None,'duplex':read(folder/'duplex'),
            **{k:number(folder/'statistics'/k) for k in COUNTERS}}

def sample(label,ping=False,fs=Path('/sys/class/net')):
    if label not in ('baseline','switch','recheck','health'): raise ValueError('unknown label')
    primary,gateway=route()
    interfaces=[netdata(p,p.name==primary) for p in sorted(fs.glob('*')) if p.name!='lo'
                and (p.name==primary or (p/'device').exists())]
    disk=shutil.disk_usage('/')
    memory=read('/proc/meminfo') or ''
    def kb(key):
        m=re.search('^'+key+r':\s+(\d+)',memory,re.M)
        return int(m[1]) if m else None
    free=kb('MemAvailable')
    total=kb('MemTotal')
    rec={'version':1,'label':label,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
         'disk_used_pct':round(100*disk.used/disk.total,1),
         'ram_available_pct':round(100*free/total,1) if total and free is not None else None,
         'cpu_count':os.cpu_count(),'load_1min':round(os.getloadavg()[0],2),
         'interfaces':interfaces,'gateway_test':ping_local(gateway) if ping else {'status':'off'}}
    flags=[]
    if rec['disk_used_pct']>=85: flags.append('root storage at or above 85%')
    if rec['ram_available_pct'] is not None and rec['ram_available_pct']<10: flags.append('available memory below 10%')
    if not primary: flags.append('no unique IPv4 default route or ip command unavailable')
    if not any(row['default'] and row['state'] in ('up','unknown') for row in interfaces):
        flags.append('default link could not be confirmed')
    for row in interfaces:
        if row['default'] and row['duplex']=='half': flags.append('check half duplex')
    if ping and rec['gateway_test'].get('status')!='measured': flags.append('gateway ICMP unavailable or skipped')
    if rec['gateway_test'].get('loss_pct',0)>0: flags.append('missing gateway replies, check ICMP policy')
    rec['observations']=flags
    return rec

def compare(a,b):
    print('A',a['label'],a['utc'],'  B',b['label'],b['utc'])
    print('Gateway samples',a['gateway_test'],'->',b['gateway_test'])
    print('Deltas include all traffic between snapshots. Do not compare across reboots.')
    found=False
    for x in a['interfaces']:
        for y in b['interfaces']:
            if x['interface']!=y['interface']: continue
            found=True
            print(x['interface'],'speed (Mb/s)',x['mbps'],'->',y['mbps'],'duplex',x['duplex'],'->',y['duplex'])
            for k in COUNTERS:
                m,n=x.get(k),y.get(k)
                if type(m)==int and type(n)==int:
                    print('  ',k, n-m if n>=m else 'counter reset')
    if not found: print('No common interface. Results are inconclusive.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--label',choices=['baseline','switch','recheck','health'],default='health')
    p.add_argument('--ping-gateway',action='store_true',help='Only the single private IPv4 default gateway, ten probes')
    p.add_argument('--compare',nargs=2,metavar=('FIRST','SECOND'),type=Path)
    a=p.parse_args()
    if a.compare:
        try: compare(*(json.loads(f.read_text()) for f in a.compare))
        except (OSError,ValueError,TypeError,KeyError,AttributeError): p.error('Expected two local labcheck JSON files')
        return 0
    rec=sample(a.label,a.ping_gateway)
    print(json.dumps(rec,indent=2 if a.label!='health' else None))
    return 0 if rec['interfaces'] else 2
if __name__=='__main__': sys.exit(main())
