"""Compare 20 seconds of manually triggered activity across M8T applications."""
from __future__ import annotations
from collections import Counter
import argparse
import re
import sys
import time
from frames import Invalid, find_adb, read_device, require, focus, HOME, parse
from system_report import APPS

# Only known packages with a normal launch UI. Media can resume automatically.
TARGETS = {k:v for k,v in APPS.items() if k not in
           {HOME, "com.android.systemui","com.google.android.webview","com.android.documentsui"}}
RESOURCE_LOG = 'logcat -d -b main -b system -v epoch -s ANDR-PERF-RESOURCEQS:E'
VM = ('date +%s%3N; cat /proc/uptime; '
      'for f in cpu memory io; do echo "$f"; grep "^some " /proc/pressure/$f; done; '
      'grep -E "^(pswpin|pswpout|pgmajfault) " /proc/vmstat; '
      'dumpsys thermalservice | grep "Thermal Status:"')


def counters(text):
    lines = text.strip().splitlines()
    require(len(lines)>=2 and re.fullmatch(r'\d{13}',lines[0])
            and re.fullmatch(r'\d+\.\d+ \d+\.\d+', lines[1]), "系统时间不完整")
    row = dict(epoch=int(lines[0]), time=float(lines[1].split()[0]))
    for name in ('cpu','memory','io'):
        match = re.findall('^'+name+r'\nsome [^\n]* total=(\d+)\s*$', text, re.M)
        require(len(match)==1, '缺少 PSI')
        row[name] = int(match[0])
    for name in ('pswpin','pswpout','pgmajfault'):
        match = re.findall('^'+name+r' (\d+)\s*$', text, re.M)
        require(len(match)==1,'缺少虚拟内存统计')
        row[name]=int(match[0])
    therm=re.findall(r'^\s*Thermal Status: ([0-6])\s*$',text,re.M)
    require(len(therm)==1,'温控信息缺失')
    row["thermal"]=int(therm[0])
    return row


def event_rows(text, start, end):
    """Yield timestamped resource failures in log order. Caller identity is unavailable."""
    for line in text.splitlines():
        match = re.match(r'^\s*(\d{10})\.(\d{3})\s+\d+\s+\d+\s+E ANDR-PERF-RESOURCEQS:\s+'
                         r'(?:ANDR-PERF-RESOURCEQS:\s+)?(AddAndApply|RemoveAndApply)\(\)'
                         r' \d+: Failed to (?:apply|reset) optimization(?: here)? \[(\d+),\s*(\d+)\]\s*$',line)
        if not match:
            continue
        sec,ms,action,major,minor=match.groups()
        if start<=int(sec+ms)<end:
            yield int(sec+ms), f'{action}[{major},{minor}]'


def resource_errors(text, start, end):
    return dict(sorted(Counter(key for _,key in event_rows(text,start,end)).items()))


def launch_pattern(rows):
    """Match only the observed 1.76 sequence. No inference about its cause."""
    cpu=['2,1','2,1','2,0','2,0']
    req=['3,0',*cpu,'6,0','3,0','3,61','1,2','3,0',*cpu,*cpu]
    keys=['AddAndApply['+r+']' for r in req]
    reset=['RemoveAndApply['+r+']' for r in reversed(cpu)]
    result=[]
    for i,(start,key) in enumerate(rows):
        if key!=keys[0] or i+18>len(rows):
            continue
        block=rows[i:i+18]
        times=[t for t,_ in block]
        if times!=sorted(times) or times[-1]-start>50 or [r for _,r in block]!=keys:
            continue
        delay=None
        for j in range(i+18,len(rows)):
            dt=rows[j][0]-times[-1]
            if dt>430:
                break
            tail=rows[j:j+4]
            if 370<=dt and [r for _,r in tail]==reset and 0<=tail[-1][0]-tail[0][0]<=10:
                delay=dt
                break
        result.append(dict(request_span_ms=times[-1]-start,reset_after_ms=delay))
    return result


def compare(a,b,logs):
    dt=b["time"]-a["time"]
    require(1<=dt<=60 and abs(b["epoch"]-a["epoch"]-dt*1000)<250,
            '本轮时钟跳变或用时异常')
    keys=('cpu','memory','io','pswpin','pswpout','pgmajfault')
    deltas={k:b[k]-a[k] for k in keys}
    require(min(deltas.values())>=0,'系统计数回退')
    rows=list(event_rows(logs,a['epoch'],b['epoch']))
    return dict(seconds=round(dt,2), thermal=[a['thermal'],b['thermal']],
                pressure_some_pct={k:round(deltas[k]/(dt*10000),3) for k in keys[:3]},
                vm_delta={k:deltas[k] for k in keys[3:]},
                observed_system_errors=dict(sorted(Counter(k for _,k in rows).items())),
                launch_pattern_176=launch_pattern(rows))


def histogram(before,after):
    if before:
        require((before.pid,before.since)==(after.pid,after.since),
                '进程重开或统计已重置，不能可靠比较')
        require(before.hist.keys()==after.hist.keys() and
                all(v>=before.hist[k] for k,v in after.hist.items()), '帧计数不完整')
    counts={k:v-(before.hist[k] if before else 0) for k,v in after.hist.items()}
    n=sum(counts.values())
    require(n>0 and n==after.total-(before.total if before else 0),'无新增帧或直方图合计不同')
    return dict(frames=n, bins_ge_100=sum(v for k,v in counts.items() if k>=100),
                bins_ge_1000=sum(v for k,v in counts.items() if k>=1000))


def run(read,pkg,scroll=False,cpu=False):
    require(not cpu or scroll, '--cpu 仅配合 --scroll 使用')
    require(pkg in TARGETS,'请选择支持的应用')
    product = read('getprop ro.product.model; getprop ro.product.device; getprop ro.build.version.sdk; '
                   'getprop ro.build.display.id; cmd activity get-current-user')
    require(product.strip().splitlines()==['Shanling M8T','Shanling_M8T','33','1.76','0'],
            '仅支持已验证的 M8T 1.76 主用户')
    if scroll:
        from present import manual
        return manual(read, pkg, TARGETS[pkg], cpu=cpu)
    input('确保耳机和音响安全，应用可能自动续播。停在桌面，在电脑按回车准备。')
    focus(read,HOME)
    pid=read('pidof '+pkg+'; echo status=$?').strip()
    before=None
    if pid!='status=1':
        match=re.fullmatch(r'([0-9]+)\s+status=0',pid)
        require(match,'无法读取进程状态')
        before=parse(read('dumpsys gfxinfo '+pkg),pkg)
        require(before.pid==int(match[1]),'准备期间进程已变')
    focus(read,HOME)
    a=counters(read(VM))
    print('现在请立即打开 '+TARGETS[pkg]+'，从提示起约 20 秒。保持亮屏和前台至结果显示。',flush=True)
    deadline=time.monotonic()+20
    time.sleep(4)
    focus(read,pkg)
    time.sleep(max(0,deadline-time.monotonic()))
    b=counters(read(VM))
    focus(read,pkg)
    after=parse(read('dumpsys gfxinfo '+pkg),pkg)
    focus(read,pkg)
    require(time.monotonic()<=deadline+3, '终点采样过慢，请检查 USB 调试连接。')
    frames=histogram(before,after)
    metrics=compare(a,b,read(RESOURCE_LOG))
    require(19<=metrics['seconds']<=23, '设备计时偏离观察窗口，请重新测量。')
    print('系统指标（包含后台活动）',metrics)
    print('起点已在运行' if before else '起点未发现进程，可能漏记中途重启',frames)
    print('日志只显示系统已观测到的失败条目，无调用方标识。空结果不证明没有错误。')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('package',choices=TARGETS)
    cli.add_argument('--adb')
    cli.add_argument('--scroll', action='store_true', help='手动滑动一次，对照应用和系统的显示时间')
    cli.add_argument('--cpu', action='store_true', help='配合 --scroll 查看主线程大小核运行计数和排队时间')
    args=cli.parse_args()
    if args.cpu and not args.scroll:
        cli.error('--cpu requires --scroll')
    try:
        adb=find_adb(args.adb)
        run(lambda cmd:read_device(adb,cmd),args.package,args.scroll,args.cpu)
    except (Invalid, KeyboardInterrupt, EOFError, OSError) as exc:
        print(str(exc) if isinstance(exc,Invalid) else '中止。请检查终端或调试授权。')
        sys.exit(1)
