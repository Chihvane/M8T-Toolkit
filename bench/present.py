"""Verify one short scroll against the selected window's SurfaceFlinger history."""
from __future__ import annotations

from dataclasses import dataclass
import math
import re
from statistics import median
import time

from frames import Invalid, focus, require

NS = 1_000_000
SENTINEL = 2**63 - 1
COLUMNS = ("Flags", "IntendedVsync", "FrameCompleted", "FrameDeadline", "DisplayPresentTime")


@dataclass(frozen=True)
class Layer:
    number: int
    period: int
    times: tuple[int, ...]


@dataclass(frozen=True)
class Window:
    pid: int
    epoch: int
    activity: str
    pipeline: str
    rows: tuple[tuple[int, ...], ...]


def window(text, package):
    """Reject other processes, dialogs and ambiguous windows. Never print a window title."""
    head = re.findall(r'(?m)^\s*\*\* Graphics info for pid (\d+) \[([^\]]+)\] \*\*', text)
    require(len(head) == 1 and head[0][1] == package and int(head[0][0]) > 0, '主进程不唯一')
    parts = text.split('---PROFILEDATA---')
    require(len(parts) == 3, '请只保留一个应用窗口')
    headers = re.findall(r'(?m)^Window: (.+)$', parts[0])
    require(len(headers) == 1, '图形窗口不唯一')
    m = re.fullmatch(re.escape(package) + r'/([A-Za-z_.$][A-Za-z0-9_.$]{0,250})', headers[0])
    require(m, '无法匹配窗口组件')
    block = parts[0].rsplit('Window: ', 1)[1]
    epoch = re.findall(r'(?m)^Stats since: (\d+)ns\b', block)
    kind = re.findall(r'(?m)^Pipeline=Skia \((OpenGL|Vulkan)\)\s*$', parts[0])
    require(len(epoch) == len(kind) == 1 and int(epoch[0]) > 0, '缺少时间基准或管线类型')
    lines = parts[1].strip().splitlines()
    require(2 <= len(lines) <= 121, '帧表长度不兼容')
    fields = lines[0].rstrip(',').split(',')
    require(all(fields.count(k) == 1 for k in COLUMNS), '帧时间列不完整')
    indexes = [fields.index(k) for k in COLUMNS]
    rows = []
    for line in lines[1:]:
        values = line.rstrip(',').split(',')
        require(len(values) == len(fields) and
                all(re.fullmatch(r'-?[0-9]{1,19}', values[i]) for i in indexes), '帧时间无效')
        rows.append(tuple(int(values[i]) for i in indexes))
    return Window(int(head[0][0]), int(epoch[0]), m[1], kind[0], tuple(rows))


def layer_command(package, activity):
    # Output only an integer layer ID and timings. Never interpolate raw layer names.
    require(re.fullmatch(r'[A-Za-z0-9_.]{1,100}', package) and
            re.fullmatch(r'[A-Za-z_.$][A-Za-z0-9_.$]{0,250}', activity), '组件名不兼容')
    target = package + '/' + activity
    return ("dumpsys SurfaceFlinger --list | grep -F '" + target +
            "' | while IFS= read -r n; do case \"$n\" in " +
            "'" + target + "(BLAST)#'*|'" + target + "#'*) " +
            "num=\"${n##*#}\"; case \"$num\" in ''|*[!0-9]*) continue;; esac; "
            "printf 'id %s\\n' \"$num\"; dumpsys SurfaceFlinger --latency \"$n\";; esac; done")


def layer(text):
    require(text.strip().startswith("id "), "没有可用的显示图层")
    records = []
    for chunk in re.split(r'(?m)^id ', text.strip()):
        if not chunk.strip():
            continue
        lines = chunk.strip().splitlines()
        require(len(lines) >= 2 and re.fullmatch(r'[0-9]{1,12}', lines[0]) and
                re.fullmatch(r'[0-9]{7,9}', lines[1]), '图层标识或刷新周期不可用')
        period = int(lines[1])
        require(16_600_000 <= period <= 16_800_000, '仅校验过 60 Hz 屏幕')
        samples = []
        incomplete = False
        for row in lines[2:]:
            require(re.fullmatch(r'\s*\d{1,19}\s+\d{1,19}\s+\d{1,19}\s*', row), '图层记录格式异常')
            request, present, _ = map(int, row.split())
            if present in (0, SENTINEL):
                if samples or request != 0:
                    incomplete = True
                continue
            require(not incomplete, '显示记录中途缺失，不能跨过空记录计时')
            require(0 < request < SENTINEL and 0 < present < 10**17, '显示时间无效')
            samples.append(present)
        if samples:
            require(len(samples) <= 127 and all(v < w for v, w in zip(samples, samples[1:])),
                    '显示时间缺失或重复')
            records.append(Layer(int(lines[0]), period, tuple(samples)))
    require(len(records) == 1, '无法定位唯一的有效图层，确认页面已加载且没有浮窗')
    return records[0]


def stats(before, after, previous, current):
    require((before.pid, before.epoch, before.activity, before.pipeline) ==
            (after.pid, after.epoch, after.activity, after.pipeline), '进程、组件或窗口变化')
    require((previous.number, previous.period) == (current.number, current.period), '显示图层变化')
    old, now = previous.times, current.times
    require(old and old[-1] in now, '滑动过长，无法确认采样起点')
    k = now.index(old[-1]) + 1
    require(old[-k:] == now[:k], '图层历史不连续')
    fresh = now[k:]
    require(len(fresh) >= 41, '显示样本不足，请在可滚动长列表上连续滑动约一秒')
    selection = fresh[:41]
    matched = [r for r in after.rows if r[4] in selection]
    require([r[4] for r in matched] == list(selection), '应用与显示时间未能逐帧匹配')
    boundary = max((row[1] for row in before.rows if 0 < row[1] < 10**17), default=0)
    require(0 < boundary < matched[0][1], '应用端没有新的绘制记录')
    start_index = after.rows.index(matched[0])
    require(list(after.rows[start_index:start_index+41]) == matched, '应用记录中间有其他帧')
    require(all(f == 0 and 0 < t < done <= p < t+10**9
                and (due == SENTINEL or t < due < t+10**9)
                for f, t, done, due, p in matched), '包含窗口变化帧或无效时间')
    require(all(a[1] < b[1] for a, b in zip(matched, matched[1:])), '回调起点不连续')
    gaps = [(y-x)/NS for x, y in zip(selection, selection[1:])]
    spaced = sum(gap > 25 and b[1]-a[1] > 25*NS
                 for gap, a, b in zip(gaps, matched, matched[1:]))
    first = matched[0]
    first_late = None if first[3] == SENTINEL else first[2] > first[3]
    lead = [(p-t)/NS for _, t, _, _, p in matched]
    work = [(d-t)/NS for _, t, d, _, _ in matched]
    late = [d > due for _, _, d, due, _ in matched if due != SENTINEL]
    require(late, '没有可用的帧截止时间')
    return dict(pipeline=after.pipeline, new=len(fresh), intervals=len(gaps),
                over25=sum(x > 25 for x in gaps), largest_ms=round(max(gaps), 3),
                present_ms=round(median(lead), 3), draw_ms=round(median(work), 3),
                present_p95_ms=round(sorted(lead)[math.ceil(.95*len(lead))-1], 3),
                late=sum(late), known=len(late), spaced=spaced, first_late=first_late)


def measure(read, package, move, *, cpu=False):
    require(re.fullmatch(r'[A-Za-z0-9_.]{1,100}', package), '包名不兼容')
    focus(read, package)
    command = 'dumpsys gfxinfo ' + package + ' framestats'
    before = window(read(command), package)
    query = layer_command(package, before.activity)
    focus(read, package)
    probe = layer(read(query))
    time.sleep(.35)
    start = layer(read(query))
    require(probe == start, '此页仍在更新，请停在静止列表，避开动态封面或计时器')
    if cpu:
        import cluster
        counters = '主线程 CPU 计数不可用，保留独立的显示统计。'
        try:
            initial = cluster.sample(read, package, before.pid)
        except (Invalid, OSError):
            initial = None
        focus(read, package)
    move()
    if cpu and initial is not None:
        try:
            final = cluster.sample(read, package, before.pid)
            counters = cluster.summary(initial, final)
        except (Invalid, OSError):
            pass
    focus(read, package)
    after = window(read(command), package)
    current = layer(read(query))
    focus(read, package)
    report = stats(before, after, start, current)
    if cpu:
        report['cpu'] = counters
    return report


def manual(read, package, name, *, cpu=False):
    input('打开应用可能自动续播。请先放好耳机或音响，确认停播，在 ' + name + ' 打开静止的长列表，保持亮屏，准备好后在电脑按回车。')

    def swipe():
        print('现在连续滑动一次，约一秒，停手后保持页面不动。', flush=True)
        time.sleep(3.5)

    r = measure(read, package, swipe, cpu=cpu)
    if cpu:
        print(r['cpu'])
    print(f"{r['pipeline']} · 本轮新增 {r['new']} 帧。前 40 个显示间隔中，"
          f"{r['over25']} 个超过 25 ms，最长 {r['largest_ms']} ms。")
    if r['over25']:
        print(f"其中 {r['spaced']} 次在应用帧的计划起点之间也已超过 25 ms。")
    print(f"从计划绘制到实际显示的中位数 {r['present_ms']} ms，P95 {r['present_p95_ms']} ms。"
          f"到绘制完成的中位数 {r['draw_ms']} ms。")
    first = {None: '无截止时间', False: '按时', True: '超时'}[r['first_late']]
    print(f"这段首个匹配帧{first}。应用超时 {r['late']}/{r['known']}，另有 {41-r['known']} 帧无有效截止时间。")
    print('本工具无法确认手指持续移动。请排除中途停手和页面自动刷新。结果不能代表触摸延迟或音频表现。')
