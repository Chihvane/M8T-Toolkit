"""Read graphics history for selected apps on a single M8T. No UI, resets or raw logs."""
from __future__ import annotations

import re
import sys

from frames import Invalid, find_adb, read_device, require

APPS = {
    "com.shanling.MusicApp": "山灵音乐",
    "com.apple.android.music": "Apple Music",
    "com.apple.android.music.classical": "Apple Music Classical",
    "com.aspiro.tidal": "TIDAL",
    "com.spotify.music": "Spotify",
    "com.kugou.viper": "酷狗蝰蛇",
    "com.tencent.qqmusic": "QQ 音乐",
    "com.tencent.freemusic": "QQ 音乐简洁版",
    "com.android.chrome": "Chrome",
    "com.google.android.webview": "WebView",
    "com.android.launcher3": "Launcher3",
    "com.android.systemui": "System UI",
    "com.android.settings": "系统设置",
    "com.android.documentsui": "系统文件选择器",
    "com.tencent.android.qqdownloader": "应用宝",
    "com.apkpure.aegon": "APKPure",
    "com.tencent.mobileqq": "手机 QQ",
}


def parse_row(block):
    """Use the system's own percentiles. Do not combine process-window histories."""
    def field(name, pattern):
        values = re.findall('^' + re.escape(name) + r':[ \t]*(' + pattern + r')[ \t]*$', block, re.M)
        require(len(values) == 1, '记录不完整或含歧义')
        return values[0]

    def num(name):
        return int(field(name, r'[0-9]{1,16}'))

    version = num("Version")
    total = num("Total frames rendered")
    if not total:
        return None
    start, end = [int(field(name, r'[0-9]{1,19}ns')[:-2]) for name in ("Stats since", "Stats end")]
    require(0 < start < end, '时间区间异常')
    jank = int(field('Janky frames', r'[0-9]{1,15} \([0-9.]+%\)').split()[0])
    ui = num("Number Slow UI thread")
    require(0 <= jank <= total and 0 <= ui <= total, '异常帧计数')
    bins = {}
    for pair in field("HISTOGRAM", r'[^\r\n]+').split():
        m = re.fullmatch(r'([0-9]{1,6})ms=([0-9]{1,12})', pair)
        require(m and int(m[1]) not in bins, '直方图不兼容')
        bins[int(m[1])] = int(m[2])
    require({5, 950, 1000, 4950} <= bins.keys() and sum(bins.values()) == total, '直方图合计不符')
    p90, p99 = [int(field(k + 'th percentile', r'[0-9]{1,6}ms')[:-2]) for k in ('90', '99')]
    require(0 < p90 <= p99 <= 4950, '百分位不可用')
    record = dict(version=version, frames=total, janky=jank, slow_ui=ui, p90_ms=p90, p99_ms=p99,
                  bins_ge_1000=sum(n for ms, n in bins.items() if ms >= 1000))
    return start, end, record


def history(raw):
    """Group records by package. Refuse incomplete or overlapping time ranges."""
    parts = re.split(r'(?m)^Package:[ \t]*', raw)
    require(len(parts) > 1, '未读取到系统图形统计')
    samples = {key: [] for key in APPS}
    errors = set()
    for block in parts[1:]:
        pkg = block.partition('\n')[0].strip()
        if pkg not in APPS:
            continue
        try:
            item = parse_row(block)
        except Invalid:
            errors.add(pkg)
            continue
        if item:
            samples[pkg].append(item)
    result = {}
    for pkg, rows in samples.items():
        rows.sort(key=lambda x: x[0])
        if pkg in errors or any(a[1] > b[0] for a, b in zip(rows, rows[1:])):
            result[pkg] = None
        else:
            result[pkg] = [entry for _, _, entry in reversed(rows)]
    return result


def render(data):
    lines = ['应用 | 版本码 | 帧数 | Jank | 慢 UI | P90 ms | P99 ms | ≥1s 档',
             '---|---:|---:|---:|---:|---:|---:|---:']
    for name, rows in data.items():
        label = APPS[name]
        if not rows:
            lines.append(label+' | '+('不完整或重叠' if rows is None else '无有效记录')+' | — | — | — | — | — | —')
            continue
        for row in rows:
            lines.append(f"{label} | {row['version']} | {row['frames']} | {row['janky']} "
                         f"({row['janky']/row['frames']:.1%}) | {row['slow_ui']} | {row['p90_ms']} | "
                         f"{row['p99_ms']} | {row['bins_ge_1000']}")
    return '\n'.join(lines)


def report(read):
    identity = read('getprop ro.product.model; getprop ro.product.device; getprop ro.build.version.sdk; '
                    'getprop ro.build.display.id; cmd activity get-current-user')
    require(identity.strip().splitlines() == ['Shanling M8T','Shanling_M8T','33','1.76','0'],
            '请确认 M8T 1.76、Android 13 与主用户')
    return history(read('dumpsys graphicsstats'))


def main():
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--adb', help='Path to the official adb binary')
    adb = find_adb(cli.parse_args().adb)
    print(render(report(lambda c: read_device(adb,c))))
    print('\n同一应用按新到旧显示。时间窗和页面可能不同，不能用于跨应用排名。'
          ' ≥1s 是图形帧耗时档，不能据此判断音频是否中断。')


if __name__ == '__main__':
    try:
        main()
    except (Invalid, OSError, KeyboardInterrupt) as exc:
        print(str(exc) if isinstance(exc,Invalid) else '读取中止。请检查 USB 调试授权和终端。')
        sys.exit(1)
