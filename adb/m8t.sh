#!/system/bin/sh
# M8T Toolkit | Android 13 shell | UTF-8, LF
# adb -d shell -T sh -s -- check < m8t.sh
# Modes: check, firmware, status, apply, restore. No root.
PATH=/system/bin:/system/xbin
export PATH
umask 077
dir=/data/local/tmp/m8t-animations-v1
saved=$dir/original
lock=$dir/lock
w=window_animation_scale
t=transition_animation_scale
a=animator_duration_scale
pending=no

fail() { printf '停止 / STOP  %s\n' "$1"; exit 1; }
supported() {
    [ "$(id -u)" = 2000 ] &&
    [ "$(getprop ro.product.model)" = "Shanling M8T" ] &&
    [ "$(getprop ro.product.device)" = Shanling_M8T ] &&
    [ "$(getprop ro.build.version.sdk)" = 33 ] &&
    [ "$(getprop ro.build.display.id)" = 1.76 ] &&
    [ "$(cmd activity get-current-user)" = 0 ]
}

# Only accept ordinary animation factors in [0,10] and an absent setting.
valid() {
    case "$1" in
        null) return 0 ;;
        ''|*[!0-9.]*) return 1 ;;
    esac
    printf '%s\n' "$1" | grep -Eq '^([0-9]([.][0-9]{1,8})?|10([.]0{1,8})?)$'
}

scale() {
    value=$(settings get global "$1") || return 1
    valid "$value" || return 1
    if [ "$value" = null ]; then
        # Distinguish absence from a literal string "null" or an unreadable table.
        settings list global | awk -F= -v key="$1" '
            $1 == key { found=1 }
            $1 == "airplane_mode_on" || $1 == "device_provisioned" { ok=1 }
            END { exit !(ok && !found) }
        ' || return 1
    fi
    printf '%s\n' "$value"
}

snapshot() {
    x=$(scale "$w") && y=$(scale "$t") && z=$(scale "$a")
}

off() {
    printf '%s\n' "$1" | grep -Eq '^0([.]0+)?$'
}
all_off() { off "$x" && off "$y" && off "$z"; }

app() {
    # Check known packages for user 0, without exporting their installation paths.
    cmd package path --user 0 "$1" | grep '^package:' >/dev/null || return 0
    dumpsys package "$1" | awk -v label="$2" '
        BEGIN { ver="?" }
        /^[ \t]*versionName=[0-9]/ && ver=="?" {
            v=$0; sub(/.*versionName=/,"",v); sub(/[ \t].*/,"",v)
            if (v ~ /^[0-9.]+$/ && length(v)<=24) ver=v
        }
        /^[ \t]*(arm64|arm):[ \t]*\[status=/ {
            abi=$1; sub(/:.*/,"",abi)
            art="?"; reason="?"
            s=$0; sub(/.*\[status=/,"",s); sub(/\].*/,"",s)
            if (s ~ /^(verify|speed|speed-profile|everything|quicken|run-from-apk|run-from-apk-fallback|run-from-apk-vdex-fallback|unknown|space|space-profile|extract)$/) art=s
            r=$0; sub(/.*\[reason=/,"",r); sub(/\].*/,"",r)
            if (r ~ /^(first-boot|boot-after-ota|boot-after-mainline-update|post-boot|install|install-fast|install-bulk|install-bulk-secondary|install-bulk-downgraded|install-bulk-secondary-downgraded|bg-dexopt|ab-ota|inactive|cmdline|shared|prebuilt|unknown|vdex)(-dm)?$/) reason=r
            key="ART(" abi ")=" art " reason=" reason
            if (!(key in counts)) order[++groups]=key
            counts[key]++
        }
        END {
            printf "%s  version=%s", label, ver
            if (!groups) printf "  ART=?"
            for (i=1; i<=groups && i<=6; i++) printf "  %s x%d", order[i],counts[order[i]]
            if (groups>6) printf "  +%d groups", groups-6
            print ""
        }
    '
}

policy_value() {
    # Distinguish absent keys from failed reads and the literal string "null".
    raw=$(settings get global "$1") || raw=error
    case "$1:$raw" in
        always_finish_activities:0|always_finish_activities:1|cached_apps_freezer:enabled|cached_apps_freezer:disabled|cached_apps_freezer:device_default)
            printf '%s' "$raw"; return ;;
        *:null)
            if { settings list global && echo __M8T_LIST_OK__; } | awk -F= -v name="$1" '
                $1==name { present=1 }
                $1=="airplane_mode_on" || $1=="device_provisioned" { known=1 }
                END { exit !($0=="__M8T_LIST_OK__" && known && !present) }
            '; then printf 'unset'; return; fi ;;
    esac
    printf '?'
}

node() {
    if IFS= read -r token < "$1"; then
        case "$2:$token" in
            gov:walt|gov:schedutil|gov:performance|gov:powersave|gov:ondemand|gov:conservative|gov:userspace)
                printf '%s' "$token"; return ;;
            freq:*) case "$token" in ''|*[!0-9]*|?????????*) ;; *) printf '%s' "$token"; return ;; esac ;;
            cpus:*) case "$token" in ''|*[!0-7,-]*|????????????????*) ;; *) printf '%s' "$token"; return ;; esac ;;
        esac
    fi
    printf '?'
}

pressure() {
    awk '$1=="some" && $2 ~ /^avg10=[0-9]+[.][0-9]+$/ {
        v=substr($2,7); if (v+0<=100 && length(v)<=8) { print v; found=1; exit }
    } END { exit !found }' "/proc/pressure/$1" || printf '?'
}

health() {
    printf '策略 / always_finish_activities=%s  cached_apps_freezer=%s\n' \
        "$(policy_value always_finish_activities)" "$(policy_value cached_apps_freezer)"
    dumpsys power | awk '
        /^[ \t]*Battery saver state machine:/ { scope=4; next }
        scope>0 {
            scope--
            if ($1 ~ /^full=(true|false)$/) full=substr($1,6)
            if ($1 ~ /^adaptive=(true|false)$/) adaptive=substr($1,10)
        }
        END { printf "省电 / Battery saver  full=%s  adaptive=%s\n", (full?full:"?"), (adaptive?adaptive:"?") }
    '
    printf 'CPU 分组 / cpuset  top-app=%s  foreground=%s\n' \
        "$(node /dev/cpuset/top-app/cpus cpus)" "$(node /dev/cpuset/foreground/cpus cpus)"
    for id in 0 4; do
        p=/sys/devices/system/cpu/cpufreq/policy$id
        printf 'policy%s  governor=%s  min/current/max kHz  %s / %s / %s\n' \
            "$id" "$(node "$p/scaling_governor" gov)" "$(node "$p/scaling_min_freq" freq)" \
            "$(node "$p/scaling_cur_freq" freq)" "$(node "$p/scaling_max_freq" freq)"
    done
    awk '
        $2 ~ /^[0-9]+$/ && $3=="kB" { mem[$1]=int($2/1024) }
        END {
            printf "可用内存 / MemAvailable  %s MiB  SwapFree/Total  %s / %s MiB\n", \
                (("MemAvailable:" in mem)?mem["MemAvailable:"]:"?"), \
                (("SwapFree:" in mem)?mem["SwapFree:"]:"?"), (("SwapTotal:" in mem)?mem["SwapTotal:"]:"?")
        }
    ' /proc/meminfo
    printf '压力 / PSI some avg10 (%%)  CPU=%s  memory=%s  IO=%s\n' \
        "$(pressure cpu)" "$(pressure memory)" "$(pressure io)"
    dumpsys thermalservice | awk '
        /^[ \t]*Thermal Status: [0-6]$/ { status=$NF }
        END { print "系统热状态 / Thermal Status  " (status==""?"?":status) }
    '
}

config_hash() {
    if result=$(sha256sum "$1"); then
        case "$result" in
            "$2 "*) state=MATCH ;;
            *) state=DIFFERENT ;;
        esac
    else
        state=UNKNOWN
    fi
    printf '%s  %s\n' "$1" "$state"
}

probe() {
    if [ -e "$1" ]; then visibility=VISIBLE; else visibility=NOT_VISIBLE; fi
    printf '%s  %s\n' "$1" "$visibility"
}

firmware() {
    printf '%s\n' '与 1.76 参考配置的文件摘要比较 / Reference configuration SHA-256'
    config_hash /vendor/etc/perf/commonresourceconfigs.xml 64f97b3155929257862413708f9ae16829af932411ed086e3329fe7027c49a7c
    config_hash /vendor/etc/perf/targetresourceconfigs.xml a373e0a46f2a58f8d124768f3fb2c5447e281208ba6e4c09e5d73e6de5206557
    printf '%s\n' '参考配置中列出的接口 / Reference paths'
    probe /sys/module/msm_performance/parameters/cpu_min_freq
    probe /sys/module/msm_performance/parameters/cpu_max_freq
    probe /proc/sys/kernel/sched_boost
    probe /sys/class/devfreq/soc:qcom,cpu-cpu-ddr-bw/min_freq
    probe /sys/module/lpm_levels/parameters/bias_hyst
    printf '%s\n' '其他可对照接口 / Comparison paths'
    probe /sys/kernel/msm_performance/parameters/cpu_min_freq
    probe /sys/kernel/msm_performance/parameters/cpu_max_freq
    probe /proc/sys/walt/sched_boost
    printf '%s\n' '仅检查 shell 可见性，不能判定加速是否生效。' 'Visibility alone cannot establish boost behavior.'
}

report() {
    health
    printf '%s\n' '已识别的应用 / Known apps · counts by ART status'
    app com.tencent.qqmusic 'QQ 音乐标准版'
    app com.apple.android.music 'Apple Music'
    app com.android.settings '系统设置'
    app com.apple.android.music.classical 'Apple Music Classical'
    app com.spotify.music 'Spotify'
    app com.aspiro.tidal 'TIDAL'
    app com.kugou.viper '酷狗蝰蛇'
    app com.shanling.MusicApp '山灵音乐'
    app com.tencent.freemusic 'QQ 音乐简洁版'
    app com.android.chrome 'Chrome'
    app com.google.android.webview 'Google WebView'
    app com.android.systemui 'System UI'
    app com.android.launcher3 'Launcher3'
    app com.android.documentsui 'DocumentsUI'
    dumpsys appwidget | awk '
        /^[ \t]*Widgets:/ { live=1; sections++; next }
        live && /^[ \t]*Hosts:/ { live=0; complete=1; next }
        /^[ \t]*(Hosts|Providers|Grants|Bind permissions):/ { live=0; next }
        live && /host=HostId/ { home=($0 ~ /host=HostId\{user:0,.*pkg:com\.android\.launcher3\}/); next }
        live && /provider=/ {
            if (home && /provider=ProviderId\{user:0,.*com\.apple\.android\.music\/com\.apple\.android\.music\.widget\./) {
                if (/\.RecentlyPlayedWidgetProvider\}/) recent++
                if (/\.AppleMusicWidget\}/) play++
            }
            home=0
        }
        END {
            ok=(sections==1 && complete)
            printf "Launcher3 · Apple Music  最近播放(通常 4×3)=%s  播放控件(通常 4×1)=%s\n", (ok?recent+0:"?"), (ok?play+0:"?")
        }
    '
    printf '%s\n' '单次读数不能确定瓶颈。问号表示未知。 / Snapshot only. ? means unknown.'
}

# The local checksum includes a device/user-specific input. Never print or
# persist the raw Android ID. This detects mistakes, not a hostile shell user.
checksum() {
    bind=$(settings --user 0 get secure android_id) || return 1
    case "$bind" in ''|*[!a-fA-F0-9]*|0000000000000000) return 1 ;; esac
    [ "${#bind}" -ge 12 ] && [ "${#bind}" -le 16 ] || return 1
    digest=$(printf '%s\n' M8T_33_176_u0_v1 "$bind" "$1" "$2" "$3" | sha256sum) || return 1
    digest=${digest%% *}
    case "$digest" in *[!a-f0-9]*) return 1 ;; esac
    [ "${#digest}" = 64 ] && printf '%s\n' "$digest"
}

exists() { [ -e "$1" ] || [ -L "$1" ]; }
safe_dir() {
    [ -d "$dir" ] && [ ! -L "$dir" ] && [ "$(stat -c '%u:%a' "$dir")" = 2000:700 ]
}
load_saved() {
    safe_dir && [ -f "$saved" ] && [ ! -L "$saved" ] &&
    [ "$(stat -c '%u:%a:%h' "$saved")" = 2000:600:1 ] || return 1
    n=$(stat -c '%s' "$saved") || return 1
    [ "$n" -le 110 ] || return 1
    {
        IFS= read -r ow && IFS= read -r ot && IFS= read -r oa && IFS= read -r sig
    } < "$saved" || return 1
    valid "$ow" && valid "$ot" && valid "$oa" || return 1
    [ "$n" = "$(( ${#ow} + ${#ot} + ${#oa} + 68 ))" ] || return 1
    expected=$(checksum "$ow" "$ot" "$oa") && [ "$sig" = "$expected" ]
}

save() {
    sig=$(checksum "$x" "$y" "$z") &&
    printf '%s\n' "$x" "$y" "$z" "$sig" > "$lock/new" &&
    ! exists "$saved" && mv "$lock/new" "$saved" && load_saved &&
    [ "$x/$y/$z" = "$ow/$ot/$oa" ]
}

matches() { [ "$1" = "$2" ] || off "$1"; }
recoverable() { matches "$x" "$ow" && matches "$y" "$ot" && matches "$z" "$oa"; }

change() {
    before=$(scale "$1") && [ "$before" = "$2" ] || return 1
    [ "$2" != "$3" ] || return 0
    if [ "$3" = null ]; then
        settings delete global "$1" >/dev/null || return 1
    else
        settings put global "$1" "$3" >/dev/null || return 1
    fi
    after=$(scale "$1") && [ "$after" = "$3" ]
}

disable_one() { off "$2" || change "$1" "$2" 0.0; }

# Restore only old/zero values. Never replace a newly chosen nonzero factor.
undo() {
    supported && load_saved && snapshot && recoverable || return 1
    change "$w" "$x" "$ow" &&
    change "$t" "$y" "$ot" &&
    change "$a" "$z" "$oa" &&
    snapshot && [ "$x/$y/$z" = "$ow/$ot/$oa" ] &&
    rm "$saved"
}

finish() {
    rc=$?
    trap - 0
    trap '' HUP INT TERM
    if [ "$pending" = yes ]; then
        if undo; then
            printf '%s\n' '已自动恢复原值 / Rolled back'
        else
            printf '%s\n' '自动恢复未完成，保留备份。请核对 status 后再用 restore / Check backup'
        fi
        rc=1
    fi
    rm -f "$lock/new"
    if ! rmdir "$lock"; then
        printf '%s\n' '无法移除锁，请检查目录 / Check lock'
        rc=1
    fi
    exit "$rc"
}

main() {
    if [ "$1" = -- ]; then shift; fi
    [ "$#" -le 1 ] || fail 'check | firmware | status | apply | restore'
    mode=${1-check}
    case "$mode" in check|firmware|status|apply|restore) ;; *) fail 'check | firmware | status | apply | restore' ;; esac
    supported || fail '仅限 Shanling M8T · 1.76 · Android 13 SDK 33 · 用户 0 · ADB shell UID 2000'
    printf '%s\n' 'Shanling M8T  ·  Android 13  ·  1.76'
    if [ "$mode" = firmware ]; then firmware; return; fi
    if [ "$mode" = check ]; then report; fi
    if exists "$dir"; then safe_dir || fail '备份目录异常 / Unsafe directory'; fi
    if [ "$mode" = apply ]; then
        snapshot || fail '无法可靠读取三项动画 / Unrecognized scales'
        if all_off; then
            printf '%s\n' '已全部关闭，无需更改 / Already off'
            mode=status
        fi
    fi
    if [ "$mode" = apply ] || [ "$mode" = restore ]; then
        if [ "$mode" = apply ] && ! exists "$dir"; then
            mkdir "$dir" || fail '无法创建备份目录 / Cannot create directory'
        fi
        safe_dir || fail '未找到安全备份目录 / No safe directory'
        mkdir "$lock" || fail '已有操作或遗留锁 / Locked'
        trap finish 0
        trap 'exit 1' HUP INT TERM
    elif exists "$lock"; then
        printf '%s\n' '警告  已有操作或遗留锁 / Locked'
    fi
    snapshot || fail '无法可靠读取三项动画 / Unrecognized scales'
    printf '窗口 / 过渡 / Animator  %s / %s / %s\n' "$x" "$y" "$z"
    if exists "$saved"; then
        load_saved || fail '备份已损坏、来自其他设备或不可读 / Invalid backup'
        printf '备份原值 / Original  %s / %s / %s\n' "$ow" "$ot" "$oa"
        recoverable || fail '检测到其他改动，保留备份 / Manual changes detected'
    else
        printf '%s\n' '备份 / Backup  无 / None'
    fi
    case "$mode" in
        check|status) return 0 ;;
        restore)
            exists "$saved" || fail '没有备份 / No backup'
            undo || fail '未完成恢复，保留备份 / Restore incomplete'
            printf '%s\n' '已恢复并核对原值 / Restored'
            ;;
        apply)
            if all_off; then
                printf '%s\n' '已全部关闭，无需更改 / Already off'
                return 0
            fi
            ! exists "$saved" || fail '已保存原值，请先 restore / Backup exists'
            save || fail '备份写入或校验失败，未改动画 / Backup failed'
            pending=yes
            supported && disable_one "$w" "$ow" && disable_one "$t" "$ot" &&
                disable_one "$a" "$oa" && snapshot && all_off || fail '写入或回读失败 / Apply failed'
            pending=no
            printf '%s\n' '三项动画已关闭，保留本机备份 / Applied. Keep the backup.'
            ;;
    esac
}

main "$@" </dev/null 2>/dev/null
