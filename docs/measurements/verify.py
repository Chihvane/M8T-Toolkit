"""Verify the bundled anonymous M8T measurements. Python 3.10+, no dependencies.

Run python verify.py [--lang zh|en|both]. All times are relative, in nanoseconds.
The frame clock starts at the last launcher wm_resume_activity following Settings
pause. Each animation clock starts at its own launchingActivity event. Animation
offsets were recorded at 0.01 ms precision. Only the activity end and the two
kinds of candidate final animation markers are retained. "na" means the widget
was not evaluated in that experiment. No device or network access.
"""
import argparse
import csv
from collections import defaultdict
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path
from statistics import mean, median
import sys

DIGEST = '6ed72d4e52481ac5918e7d82a6af3a042e309036160e852161508effe50e4fbe'
ORDERS = ('ABCCBA', 'DBAABDBAD')
SCALES = {'A': ('0.5', '0.5', '0.5'), 'B': ('0', '0', '0'),
          'C': ('0', '0', '0.5'), 'D': ('0.5', '0.5', '0')}
DIRECTIONS = ('home_to_qq', 'qq_to_home')
# Independent per-trial reference values, ms, in original order.
CHECKS = {
    'all': '146.008969 189.179755 154.375816 47.282861 41.145163 32.749789',
    'ordinary': '146.008969 189.179755 154.375816 19.551708 30.034456 17.486134',
    'home_to_qq': ('430.52 299.56 356.86 379.89 311.99 395.18 403.02 280.02 '
                   '396.61 384.13 309.17 428.14 287.94 422.45 382.34'),
    'qq_to_home': ('455.2 143.63 586.97 569.73 106.59 557.35 94.94 99.81 '
                   '572.96 435.07 102.27 103.43 111.05 537.96 128.84'),
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read_groups():
    # Universal newlines make the digest portable across Git LF/CRLF checkouts.
    text = Path(__file__).with_name('evidence.csv').read_text(encoding='ascii')
    check(sha256(text.encode('ascii')).hexdigest() == DIGEST, 'CSV content changed')
    groups = defaultdict(list)
    for r in csv.DictReader(text.splitlines()):
        run, trial = int(r['run']), int(r['trial'])
        scales = tuple(r[k + '_scale'] for k in ('window', 'transition', 'animator'))
        direction = r['direction']
        if r['study'] == 'widget':
            widget = 'present' if trial <= 3 else 'removed'
            check(run == 1 and 1 <= trial <= 6 and direction == 'settings_to_home'
                  and r['qq_layout'] == 'large_text' and r['widget_4x3'] == widget
                  and scales == SCALES['B'], 'Unexpected widget conditions')
        else:
            check(r['study'] == 'scale' and direction in DIRECTIONS
                  and r['qq_layout'] == 'default' and r['widget_4x3'] == 'na'
                  and scales == SCALES[ORDERS[run-1][trial-1]], 'Unexpected animation conditions')
        groups[direction, run, trial].append((r['signal'], int(r['start_ns']), int(r['stop_ns'])))
    check(len(groups) == 36, 'Expected six Home trials and fifteen two-way transitions')
    return groups


def frame_peaks(rows):
    valid = []
    for signal, start, stop in rows:
        if signal == 'flag_8' or not 0 <= start < 700_000_000:
            continue
        check(signal in ('flag_0', 'flag_1') and stop > start, 'Invalid frame')
        valid.append((signal, start, D(stop - start) / 1_000_000))
    ordinary = [ms for signal, _, ms in valid if signal == 'flag_0']
    check(len(valid) == len({s for _, s, _ in valid}) == 4 and len(ordinary) == 3,
          'Expected three ordinary frames and one visibility frame')
    return max(ms for _, _, ms in valid), max(ordinary)


def last_marker(rows):
    check(sum(signal == 'activity_finish' for signal, _, _ in rows) == 1,
          'Expected one Activity end')
    check(all(start == 0 and 0 < stop < 1_100_000_000 for _, start, stop in rows),
          'Marker outside capture')
    # Activity end is kept for inspection. The comparison uses animation events.
    stops = [stop for signal, _, stop in rows
             if signal in ('animating_finish', 'AR_onAnimationFinished')]
    check(stops, 'No animation endpoint')
    return D(max(stops)) / 1_000_000


def calculate():
    groups = read_groups()
    trials = defaultdict(list)
    for i in range(1, 7):
        peak, ordinary = frame_peaks(groups['settings_to_home', 1, i])
        trials['all'].append(peak)
        trials['ordinary'].append(ordinary)
    for direction in DIRECTIONS:
        for run, order in enumerate(ORDERS, 1):
            for i in range(1, len(order) + 1):
                trials[direction].append(last_marker(groups[direction, run, i]))
    for key, expected in CHECKS.items():
        check(trials[key] == list(map(D, expected.split())), 'Trial mismatch for ' + key)
    result = []
    for key in ('all', *DIRECTIONS, 'ordinary'):
        if key in DIRECTIONS:
            # Mixed-scale trials C and D stay in the data and per-trial checks.
            # Neither contributes to the all-0.5 versus all-0 comparison.
            groups_by_scale = defaultdict(list)
            for condition, duration in zip(''.join(ORDERS), trials[key], strict=True):
                groups_by_scale[condition].append(duration)
            check([len(groups_by_scale[c]) for c in 'ABCD'] == [5, 5, 2, 3], 'Scale counts')
            first, second = groups_by_scale['A'], groups_by_scale['B']
            stat = mean
        else:
            first, second = trials[key][:3], trials[key][3:]
            stat = median
        before, after = stat(first), stat(second)
        reduction = before - after
        result.append((key, len(first), stat.__name__, before, after, reduction,
                       D(100) * reduction / before))
    return result


def report(results, chinese):
    if chinese:
        names = ('设置回桌面，含首帧', '热切回 QQ，动画结束', 'QQ 回桌面，动画结束',
                 '补充，同组桌面普通帧')
        print('| 指标 | 每组次数 | 统计量 | 调整前 ms | 调整后 ms | 缩短 ms | 缩短比例 |')
    else:
        names = ('Settings to Home, visibility included', 'Warm QQ entry, final animation',
                 'QQ to Home, final animation', 'Secondary, same Home trials, ordinary only')
        print('| Metric | n per group | Statistic | Before ms | After ms | Shorter by ms | Reduction |')
    print('|---|---:|---|---:|---:|---:|---:|')
    for name, (_, n, stat, a, b, delta, pct) in zip(names, results, strict=True):
        if chinese:
            stat = {'mean': '均值', 'median': '中位数'}[stat]
        print(f'| {name} | {n} | {stat} | {a:.3f} | {b:.3f} | {delta:.3f} | {pct:.1f}% |')
    print()
    if chinese:
        print('同一台 M8T，全程固件 1.76。桌面取恢复后 700 ms 内每次最慢帧，移除 4×3 最近播放组件，保留 4×1，QQ 在后台使用大字布局。')
        print('动画对照使用 QQ 默认布局和同一进程，交叉测试三项均为 0.5 倍和三项均关闭。缩短比例用未舍入的差值除以基线值。')
        print('样本量小，桌面顺序固定，预热及追踪条件有差异。未比较固件版本，也未测量整机速度、触摸响应或播放质量。')
    else:
        print('One M8T on unchanged firmware 1.76. Home uses the worst frame per trial within 700 ms of launcher resume. The 4×3 Recently Played widget was removed, the 4×1 stayed, and QQ was in large-text mode in the background.')
        print('Animation trials compared all three scales at 0.5× with all three off in the same warm QQ process with default layout. Reduction uses unrounded (before − after) / before.')
        print('Small samples, fixed widget order, mixed warm-up and tracing conditions. Firmware upgrades, overall speed, input latency and playback quality were not measured.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lang', choices=('zh', 'en', 'both'), default='both')
    args = parser.parse_args()
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    try:
        results = calculate()
    except (ValueError, OSError, IndexError, KeyError, csv.Error) as error:
        raise SystemExit(f'Verification failed / 核验失败 · {error}') from None
    if args.lang in ('zh', 'both'):
        report(results, True)
    if args.lang == 'both':
        print()
    if args.lang in ('en', 'both'):
        report(results, False)
