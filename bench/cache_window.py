"""Observe one M8T player process across cache transitions. No app commands or writes."""
import argparse
from dataclasses import dataclass
import re
import sys
import time
from frames import Invalid, find_adb, read_device, require
from system_report import APPS

PLAYERS = {k:APPS[k] for k in ('com.apple.android.music','com.apple.android.music.classical',
          'com.aspiro.tidal','com.spotify.music','com.shanling.MusicApp','com.kugou.viper',
          'com.tencent.qqmusic','com.tencent.freemusic')}
IDENTITY = ('getprop ro.product.model; getprop ro.product.device; getprop ro.build.version.sdk; '
            'getprop ro.build.display.id; cmd activity get-current-user; getconf CLK_TCK')
# Read counters directly. Do not ask a suspended app to answer a binder call.
READ = r'''p=$(pidof PLAYER) || exit 1
case "$p" in ''|*[!0-9]*) exit 1;; esac
u=$(awk '/^Uid:/{print $2}' /proc/$p/status)
case "$u" in ''|*[!0-9]*) exit 1;; esac
cat /proc/uptime
echo "$p $u"
awk '{print $22,$14+$15}' /proc/$p/stat
cat /proc/$p/schedstat
cmd activity get-uid-state "$u"
grep '^frozen ' /sys/fs/cgroup/uid_$u/pid_$p/cgroup.events
dumpsys power | grep 'mWakefulness='
awk '{print $22}' /proc/$p/stat
[ "$p" = "$(pidof PLAYER)" ] || exit 1'''


@dataclass(frozen=True)
class Point:
    uptime: float
    identity: tuple[int, int, int]
    ticks: int
    main: int
    state: str
    frozen: int
    power: str


def parse(text):
    match = re.fullmatch(
        r'(\d+\.\d+) \d+\.\d+\n(\d+) (\d+)\n(\d+) (\d+)\n(\d+) \d+ \d+\n'
        r'\d+ \(([A-Z_]+)\)\nfrozen ([01])\n[ \t]*mWakefulness=(\w+)\n(\d+)', text.strip())
    require(match is not None,"进程或系统状态不可用，本次停止。")
    proc,uid,born=map(int,match.group(2,3,4))
    require(born==int(match[10]) and born>0 and proc>0 and 10000<=uid<100000,
            "主进程已改变或用户不符。")
    return Point(float(match[1]),(proc,uid,born),int(match[5]),int(match[6]),
                 match[7],int(match[8]),match[9])


def delta(a,b,hz):
    dt=b.uptime-a.uptime
    require(a.identity==b.identity and dt>=1 and hz>0 and b.ticks>=a.ticks and b.main>=a.main,
            "进程、时钟或计数已变，本次停止。")
    return (b.ticks-a.ticks)*100/hz/dt, (b.main-a.main)/1e7/dt


def run(read,pkg,seconds):
    require(pkg in PLAYERS and 15<=seconds<=660,"不支持的应用或时长。")
    lines=read(IDENTITY).strip().splitlines()
    require(len(lines)==6 and lines[:5]==['Shanling M8T','Shanling_M8T','33','1.76','0']
            and lines[5].isdigit() and 0<int(lines[5])<100000,"仅限 M8T 1.76 主用户。")
    command=READ.replace('PLAYER',pkg)
    old=parse(read(command))
    print(PLAYERS[pkg],old.state,old.power,'frozen',old.frozen,flush=True)
    start=time.monotonic()
    for target in range(15,seconds+1,15):
        time.sleep(max(0,start+target-time.monotonic()))
        new=parse(read(command))
        cpu,main=delta(old,new,int(lines[5]))
        print(f'{time.monotonic()-start:.1f}s  {new.state} {new.power}  frozen {old.frozen}→{new.frozen}'
              f'  进程 {cpu:.2f}%  主线程 {main:.2f}%',flush=True)
        old=new


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('package',choices=PLAYERS)
    cli.add_argument('--seconds',type=int,default=165,help="15–660 in 15-second steps")
    cli.add_argument('--adb')
    args=cli.parse_args()
    if args.seconds % 15 or not 15<=args.seconds<=660:
        cli.error("Use multiples of 15 between 15 and 660")
    try:
        adb=find_adb(args.adb)
        run(lambda command:read_device(adb,command),args.package,args.seconds)
    except (Invalid,OSError,KeyboardInterrupt) as e:
        print(str(e) if isinstance(e,Invalid) else "读取中止。请检查 USB 授权和进程状态。")
        sys.exit(1)
