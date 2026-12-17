"""M8T frame checks. Only fixed read-only device commands. Python 3.10+."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import threading
import time

HOME = 'com.android.launcher3'
QQ = 'com.tencent.qqmusic'
SETTINGS = 'com.android.settings'
LIMIT = 4 * 1024 * 1024
NS = 1_000_000


class Invalid(Exception):
    """Only fixed diagnostics are shown. Never include raw device output."""


def require(ok, msg):
    if not ok:
        raise Invalid(msg)


def find_adb(explicit=None):
    # Python 3.10/3.11 shutil.which also checks the working directory on Windows.
    name = 'adb.exe' if os.name == 'nt' else 'adb'
    if explicit is None:
        roots = (Path(s.strip('"')) for s in os.environ.get('PATH', '').split(os.pathsep))
        candidates = (root / name for root in roots if root.is_absolute())
    else:
        candidates = [Path(explicit)]
    for candidate in candidates:
        if candidate.name.lower() != name or not candidate.is_file():
            continue
        target = candidate.resolve()
        if os.name == 'nt' and target.suffix.lower() != '.exe':
            continue
        if os.access(target, os.X_OK):
            return str(target)
    raise Invalid('未找到 adb。用 --adb 指定官方平台工具的程序路径。')


def read_device(adb, command):
    # Host shell disabled. Only command constants or fixed package names below.
    env = os.environ.copy()
    for key in ('ANDROID_SERIAL', 'ADB_SERVER_SOCKET',
                'ANDROID_ADB_SERVER_ADDRESS', 'ANDROID_ADB_SERVER_PORT'):
        env.pop(key, None)
    with subprocess.Popen([adb, '-d', 'shell', command], stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env) as proc:
        timer = threading.Timer(12, proc.kill)
        timer.start()
        try:
            data = proc.stdout.read(LIMIT + 1)
            if len(data) > LIMIT:
                proc.kill()
                raise Invalid('输出超过 4 MiB，放弃本轮。')
            require(proc.wait() == 0, 'ADB 超时或读取失败。请仅连接一台已授权的 USB 设备。')
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
    return data.decode('utf-8', errors='replace').replace('\r', '')


@dataclass
class Snapshot:
    pid: int
    since: int
    total: int
    frames: dict[int, tuple[int, int]]   # intended ns -> (flag, completion ns)
    hist: dict[int, int]


def complete(start, end):
    return start < end < 2**63 - 1 and end - start < 60_000 * NS


def frame_rows(block):
    parts = block.split('---PROFILEDATA---')
    require(len(parts) == 3, '未找到唯一桌面帧表。请关闭浮窗并回桌面预热一次。')
    rows = parts[1].strip().splitlines()
    require(rows, '桌面帧表为空。')
    fields = [v.strip() for v in rows[0].rstrip(',').split(',')]
    keys = ['Flags', 'IntendedVsync', 'FrameCompleted']
    require(all(fields.count(k) == 1 for k in keys), '帧表列不兼容。')
    indices = [fields.index(k) for k in keys]
    frames = {}
    for row in rows[1:]:
        if not row.strip():
            continue
        cells = row.strip().rstrip(',').split(',')
        require(len(cells) == len(fields), '帧记录缺列或截断。')
        values = [cells[i].strip() for i in indices]
        require(all(re.fullmatch(r'-?[0-9]{1,19}', v) for v in values), '帧时间包含无效数字。')
        flag, start, end = map(int, values)
        if flag == 8:  # invalid / skipped, seen on this firmware
            continue
        # Even a corrupt historic completion has a valid place on the timeline.
        # Keep its start for the high-water mark. Validate new rows in home_result.
        require(flag in (0, 1) and 0 < start < 2**63 - 1,
                '帧起始时间戳或标志异常。')
        require(frames.get(start, (flag, end)) == (flag, end), '相同刷新时间存在冲突帧。')
        frames[start] = (flag, end)
    require(any(complete(s, e) for s, (_, e) in frames.items()),
            '无有效桌面帧。请先手动从设置回桌面预热。')
    return frames


def parse(text, package):
    require(len(text) <= LIMIT, '输出超限。')
    headers = list(re.finditer(r'(?m)^\s*\*+ Graphics info for pid (\d{1,10}) \[([^\]]+)\]', text))
    blocks = [(int(h[1]), text[h.end():headers[i+1].start() if i+1 < len(headers) else None])
              for i, h in enumerate(headers) if h[2] == package]
    require(len(blocks) == 1 and blocks[0][0] > 0, '未找到唯一目标主进程。')
    pid, block = blocks[0]
    head = re.split(r'(?m)^\s*Window:|---PROFILEDATA---', block, maxsplit=1)[0]
    since = re.findall(r'(?m)^\s*Stats since:\s*([0-9]{1,19})ns\s*$', head)
    count = re.findall(r'(?m)^\s*Total frames rendered:\s*([0-9]{1,12})\s*$', head)
    require(len(since) == len(count) == 1 and int(since[0]) > 0, '主进程帧计数不可用。')
    total = int(count[0])
    hist, frames = {}, {}
    if package == HOME:
        frames = frame_rows(block)
    else:
        lines = re.findall(r'(?m)^\s*HISTOGRAM:[ \t]*(.*)$', head)
        require(len(lines) == 1, 'QQ 主进程没有唯一耗时直方图。')
        for item in lines[0].split():
            m = re.fullmatch(r'([0-9]{1,6})ms=([0-9]{1,12})', item)
            require(m and int(m[1]) not in hist, '直方图格式异常。')
            hist[int(m[1])] = int(m[2])
        require({5, 950, 1000, 4950} <= hist.keys() and sum(hist.values()) == total,
                '直方图档位不兼容或合计不符。')
    return Snapshot(pid, int(since[0]), total, frames, hist)


def delta(old, new):
    require((old.pid, old.since) == (new.pid, new.since),
            '进程已变更或统计已重置，不能比较。')
    require(new.total > old.total, '没有新增帧或统计回退。')
    return new.total - old.total


def home_result(old, new):
    count = delta(old, new)
    cutoff = max(old.frames)
    for start, (flag, end) in new.frames.items():
        if start > cutoff:
            require(complete(start, end), '本轮新增帧尚未完成或完成时间异常。请静置后重测。')
            continue
        previous = old.frames.get(start)
        # A previously pending frame may have completed. It remains outside this trial.
        require(previous == (flag, end) or
                (previous is not None and previous[0] == flag and
                 not complete(start, previous[1]) and complete(start, end)),
                '旧帧缺少基线记录或内容发生异常变化。')
    rows = sorted((s, f, (e-s)/NS) for s, (f, e) in new.frames.items()
                  if s > cutoff)
    require(len(rows) >= 2 and len(new.frames) <= 120 and count <= len(rows)
            and len(rows) < 120, '新帧不足、缓冲区可能已滚动或存在未记录窗口。')
    anchors = [s for s, flag, _ in rows if flag == 1]
    require(len(anchors) == 1, '未识别到唯一桌面可见性变化帧。请仅按一次 Home。')
    window = [ms for s, _, ms in rows if 0 <= s - anchors[0] < 700 * NS]
    require(len(window) >= 2, '窗口内只有首帧，无法可靠比较。')
    return len(window), max(window)


def qq_result(old, new):
    count = delta(old, new) if old else new.total
    require(count > 0, '没有新增 QQ 帧。')
    if old:
        require(old.hist.keys() == new.hist.keys() and
                all(new.hist[k] >= v for k, v in old.hist.items()), '直方图档位变更或计数回退。')
    return count, sum(v - (old.hist[k] if old else 0)
                      for k, v in new.hist.items() if k >= 1000)


def focus(read, package):
    out = read("dumpsys window displays | awk '/Display: mDisplayId=/{d=$2} /mCurrentFocus=/{print d,$0}'")
    # An inactive secondary display can be present even with a single visible UI.
    rows = [row.strip() for row in out.splitlines() if row.strip() and
            not re.fullmatch(r'\s*mDisplayId=[1-9]\d*\s+mCurrentFocus=null\s*', row)]
    require(len(rows) == 1 and re.match(r'^mDisplayId=0\s+mCurrentFocus=', rows[0]),
            '未找到唯一活动的主屏幕。请暂停其他显示器上的操作后重试。')
    out = rows[0]
    matches = re.findall(r'mCurrentFocus=Window\{[^\n}]*?\bu0\s+([\w.]+)/([\w.$]+)', out)
    require(out.count('mCurrentFocus=') == len(matches) == 1 and matches[0][0] == package and
            (package != HOME or matches[0][1].endswith('QuickstepLauncher')) and
            (package != QQ or matches[0][1].endswith('AppStarterActivity')),
            '前台页面与要求不符。检查亮屏、解锁、浮窗、快捷入口和用户空间。')


def sample(read, package):
    return parse(read(f'dumpsys gfxinfo {package} framestats'), package)


def desktop(read):
    peaks = []
    last = None
    for n in range(1, 4):
        input(f'第 {n}/3 次，手动进入系统「设置」首页，静置 2 秒后在电脑按回车。')
        focus(read, SETTINGS)
        before = sample(read, HOME)
        if last:
            require((before.pid, before.since) == (last.pid, last.since)
                    and before.total >= last.total and max(before.frames) >= max(last.frames),
                    '两轮之间桌面进程、帧时序或统计发生异常变化。请重新测量。')
        focus(read, SETTINGS)
        start = time.monotonic()
        input('现在按一次播放器 Home，静置 2 秒后在电脑按回车。')
        require(1.5 <= time.monotonic() - start <= 15, '操作时间偏离 1.5–15 秒范围。')
        focus(read, HOME)
        after = sample(read, HOME)
        focus(read, HOME)
        size, peak = home_result(before, after)
        last = after
        peaks.append(peak)
        print(f'窗口内 {size} 帧，最慢 {peak:.1f} ms')
    print(f'三次最慢帧中位数 {median(peaks):.1f} ms')
    return median(peaks)


def qq(read):
    input('先确认耳机音响安全，打开 QQ 可能续播。请在系统桌面静置后按回车。')
    focus(read, HOME)
    state = read('pidof com.tencent.qqmusic; echo status=$?').strip()
    if state == 'status=1':
        before = None
    else:
        match = re.fullmatch(r'([0-9]{1,10})\s+status=0', state)
        require(match, '无法确认 QQ 主进程状态。')
        before = sample(read, QQ)
        require(before.pid == int(match[1]), '取样时 QQ 进程变更。')
    focus(read, HOME)
    print('现在请立即点标准版普通图标，保持亮屏、停在主界面，20 秒内不要切页。', flush=True)
    time.sleep(20)
    focus(read, QQ)
    after = sample(read, QQ)
    focus(read, QQ)
    count, severe = qq_result(before, after)
    print('初始主进程已存在' if before else '初始未查到主进程，无法排除期间重启')
    print(f'QQ 主进程新增 {count} 帧，其中耗时 ≥1 秒档 {severe} 帧。含手动反应时间。')


def main():
    parser = argparse.ArgumentParser(description='M8T 帧检测 / M8T frame check')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--qq', action='store_true', help='QQ Music, one 20 s sample')
    modes.add_argument('--compare', action='store_true', help='Home, two groups of 3 trials')
    parser.add_argument('--adb', help='path to a trusted Android SDK adb executable')
    args = parser.parse_args()
    executable = find_adb(args.adb)
    def read(command):
        return read_device(executable, command)

    require(read('getprop ro.product.model').strip() == 'Shanling M8T' and
            read('getprop ro.product.device').strip() == 'Shanling_M8T' and
            read('getprop ro.build.version.sdk').strip() == '33',
            '仅支持已核对的山灵 M8T Android 13。')
    if read('getprop ro.build.display.id').strip() != '1.76':
        print('固件与 1.76 不同，请仅作探索性参考。')
    if args.qq:
        qq(read)
    else:
        print('手动测试，保持亮屏且桌面页一致。首次可先从设置返回桌面预热一次。')
        first = desktop(read)
        if args.compare:
            input('手动调整单一项目，回到同一桌面页并预热一次后按回车。')
            second = desktop(read)
            print(f'前 {first:.1f} ms，后 {second:.1f} ms，差值 {second-first:+.1f} ms。负值表示缩短。')
        print('仅比较桌面可见性变化首帧起 700 ms 内的最慢帧，不能换算成整机速度。')


if __name__ == '__main__':
    try:
        main()
    except Invalid as exc:
        print(f'未完成。{exc}')
        raise SystemExit(1)
    except (KeyboardInterrupt, EOFError, OSError, subprocess.SubprocessError):
        print('已中止，检查终端和 ADB 连接。')
        raise SystemExit(1)
