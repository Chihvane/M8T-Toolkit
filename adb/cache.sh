#!/system/bin/sh
# Recovery only. Never install a new DeviceConfig override.
PATH=/system/bin:/system/xbin
export PATH
umask 077
set -f
ns=activity_manager_native_boot
key=freeze_debounce_timeout
marker=/data/local/tmp/m8t-cache-v1-absent-600000
lock=/data/local/tmp/m8t-cache-v1-lock
fail() { printf 'STOP  %s\n' "$1"; exit 1; }
expect() {
    expected=$1
    shift
    actual=$("$@") && [ "$actual" = "$expected" ]
}
supported() {
    expect 2000 id -u &&
    expect 'Shanling M8T' getprop ro.product.model &&
    expect Shanling_M8T getprop ro.product.device &&
    expect 33 getprop ro.build.version.sdk &&
    expect 1.76 getprop ro.build.display.id &&
    expect 0 cmd activity get-current-user
}
plain_dir() { [ -d "$1" ] && [ ! -L "$1" ]; }
dir_id() {
    # Legacy markers and locks are empty directories. Include hidden entries
    # and preserve trailing newlines while checking that listing succeeded.
    plain_dir "$1" && expect 2000:700 stat -c '%u:%a' "$1" || return 1
    listing=$(ls -A "$1" && printf '.') && [ "$listing" = . ] || return 1
    identity=$(stat -c '%d:%i' "$1") || return 1
    case "$identity" in
        *[!0-9:]*|:*|*:|*:*:*) return 1 ;;
        *:*) printf '%s\n' "$identity" ;;
        *) return 1 ;;
    esac
}
value() {
    val=$(device_config get "$ns" "$key") || return 1
    case "$val" in null|120000) ;; *) return 1 ;; esac
    table=$(device_config list "$ns") || return 1
    # 'null' from get must mean absent, not a literal value. Reject duplicate
    # rows, incomplete output and disagreement between get and list.
    printf '%s\n' "$table" | awk -F= -v k="$key" -v v="$val" '
        NF && (NF<2 || !$1) {bad=1}
        /DUMP TIMEOUT|Permission Denial|TIMED OUT/ {bad=1}
        $1==k {n++; if ($0!=k "=" v) bad=1}
        END {exit !(!bad && n+0==(v=="null"?0:1))}'
}
active() {
    cfg=$(dumpsys activity settings) || return 1
    printf '%s\n' "$cfg" | awk -v ms="$1" '
        $1~/^use_freezer=/ {f++; if ($1!="use_freezer=true") bad=1}
        $1~/^freeze_debounce_timeout=/ {n++; if ($1!="freeze_debounce_timeout=" ms) bad=1}
        /DUMP TIMEOUT|Permission Denial|TIMED OUT/ {bad=1}
        END {exit !(f==1 && n==1 && !bad)}'
}
state() {
    supported && value || return 1
    case "$val" in
        null) active 600000 ;;
        120000) active 120000 ;;
    esac
}
same_dirs() {
    expect "$marker_id" dir_id "$marker" && expect "$lock_id" dir_id "$lock"
}
unlock() {
    expect "$lock_id" dir_id "$lock" && rmdir "$lock"
}
# Opt-in only. Keep the raw dump on the player. No IDs or free text in the output.
count_exits() {
    (
        dumpsys activity exit-info "$2" || echo DUMP_FAILED
    ) | awk -v label="$1" -v pkg="$2" '
        /^ACTIVITY MANAGER PROCESS EXIT INFO / {header++}
        /DUMP_FAILED|DUMP TIMEOUT|Permission Denial|TIMED OUT|SecurityException/ {bad=1}
        $1=="package:" {packages++; if ($2!=pkg) bad=1}
        $1=="ApplicationExitInfo" {records++}
        $1 ~ /^process=/ {
            p=substr($1,9)
            rows++
            if (!length(p)) {bad=1; next}
            if (p!=pkg && index(p,pkg ":")!=1) next
            if ($2 !~ /^reason=[0-9]+$/ || $0 !~ / subreason=[0-9]+ /) {bad=1; next}
            n++
            if ($2=="reason=14") {
                if ($3!="(FREEZER)" || $4 !~ /^subreason=[0-9]+$/) {bad=1; next}
                f++
                if ($4=="subreason=20") {
                    if (p==pkg) m++
                    else c++
                }
            }
        }
        END {
            if (bad || header!=1 || packages!=1 || !n || rows!=records) print label,"unavailable"
            else print label,"records",n,"freezer",f+0,"binder_main",m+0,"binder_other",c+0
        }'
}
exit_report() {
    supported || fail '设备不符 / Unsupported device'
    printf '%s\n' '仅限留存记录 / Retained records only. Unavailable = no readable matching history.'
    count_exits qqmusic com.tencent.qqmusic
    count_exits qq_lite com.tencent.freemusic
    count_exits apple com.apple.android.music
    count_exits classical com.apple.android.music.classical
    count_exits shanling com.shanling.MusicApp
    count_exits tidal com.aspiro.tidal
    count_exits spotify com.spotify.music
    count_exits viper com.kugou.viper
}
main() {
    if [ "$1" = -- ]; then shift; fi
    [ "$#" -le 1 ] || fail 'check | exits | restore'
    case "${1-check}" in
        early)
            fail '提前冻结已停用，未改动。请先检查旧设置 / Early freezing retired. No changes. Run check first.' ;;
        exits) exit_report; return $? ;;
        check)
            state || fail '设备或配置不符 / Unsupported device or configuration'
            if [ "$val" = null ]; then printf '%s\n' '原厂等待 / Stock 600000 ms'
            else printf '%s\n' '当前等待 / Current 120000 ms'; fi
            if dir_id "$marker" >/dev/null; then
                printf '%s\n' '有恢复标记 / Restore marker present'
            elif [ -e "$marker" ] || [ -L "$marker" ]; then
                printf '%s\n' '恢复标记异常，请停止 / Invalid restore marker. Stop.'
            elif [ "$val" = 120000 ]; then
                printf '%s\n' '没有恢复标记，无法确认来源 / No restore marker. Unknown origin. Stop.'
            fi
            if [ -e "$lock" ] || [ -L "$lock" ]; then printf '%s\n' '锁定 / Lock present'; fi
            return 0 ;;
        restore) ;;
        *) fail 'check | exits | restore' ;;
    esac

    state || fail '设备或配置不符 / Unsupported device or configuration'
    original=$val
    marker_id=$(dir_id "$marker") || fail '缺少安全恢复标记 / Missing or unsafe restore marker'
    cancelled=no
    trap 'cancelled=yes' HUP INT TERM
    mkdir "$lock" || fail '已有操作或遗留锁 / Locked'
    lock_id=$(dir_id "$lock") || fail '锁权限异常 / Unsafe lock'
    trap 'unlock' 0
    trap 'exit 1' HUP INT TERM
    [ "$cancelled" = no ] || fail '操作已中止 / Interrupted'

    # A prior restore may have deleted the key and stopped before rmdir.
    # In that case only retire the marker, without another configuration write.
    state && [ "$val" = "$original" ] && same_dirs ||
        fail '状态已改变 / State changed'
    if [ "$original" = 120000 ]; then
        expect 120000 device_config get "$ns" "$key" &&
            device_config delete "$ns" "$key" >/dev/null && sleep 1 ||
            fail '恢复未确认，请检查 / Restore not confirmed. Run check.'
    fi
    state && [ "$val" = null ] && same_dirs && rmdir "$marker" ||
        fail '恢复未确认，请检查 / Restore not confirmed. Run check.'
    unlock || fail '检查遗留锁 / Verify recovery lock'
    trap - 0
    printf '%s\n' '已恢复 / Stock 600000 ms'
}
main "$@" </dev/null 2>/dev/null
