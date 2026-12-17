#!/system/bin/sh
# Optional, bounded DeviceConfig override. Run through adb shell -T sh -s -- ...
PATH=/system/bin:/system/xbin
export PATH
umask 077
set -f
ns=activity_manager_native_boot
key=freeze_debounce_timeout
marker=/data/local/tmp/m8t-cache-v1-absent-600000
lock=/data/local/tmp/m8t-cache-v1-lock
locked=no
pending=no
fail() { printf 'STOP  %s\n' "$1"; exit 1; }
supported() {
    [ "$(id -u)" = 2000 ] && [ "$(getprop ro.product.model)" = 'Shanling M8T' ] &&
    [ "$(getprop ro.product.device)" = Shanling_M8T ] &&
    [ "$(getprop ro.build.version.sdk)" = 33 ] &&
    [ "$(getprop ro.build.display.id)" = 1.76 ] &&
    [ "$(cmd activity get-current-user)" = 0 ]
}
owned() {
    [ -d "$1" ] && [ ! -L "$1" ] && [ "$(stat -c '%u:%a' "$1")" = 2000:700 ]
}
value() {
    val=$(device_config get "$ns" "$key") || return 1
    # Disallow literal null, preexisting flags and ambiguous output.
    table=$(device_config list "$ns") || return 1
    line=$(printf '%s\n' "$table" | awk -F= -v k="$key" '$1==k{print $0}')
    case "$val" in
        null) [ -z "$line" ] ;;
        120000) [ "$line" = "$key=120000" ] ;;
        *) return 1 ;;
    esac
}
active() {
    cfg=$(dumpsys activity settings) || return 1
    printf '%s\n' "$cfg" | awk -v ms="$1" '
        $1=="use_freezer=true" {f++}
        $1~/^freeze_debounce_timeout=/ {n++; if ($1=="freeze_debounce_timeout=" ms) ok++}
        /DUMP TIMEOUT|Permission Denial|TIMED OUT/ {bad=1}
        END {exit !(f==1 && n==1 && ok==1 && !bad)}'
}
ready() { supported && value && [ "$val" = null ] && active 600000; }
changed() { supported && value && [ "$val" = 120000 ] && active 120000; }
quiet() {
    a=$(dumpsys audio) && m=$(dumpsys media_session) || return 1
    printf '%s\n' "$a" | awk '
        /^  players:[ \t]*$/ {on=1; n++; next}
        on && /^  ducked players/ {on=0; e++; next}
        on && NF && !/state:(idle|paused|stopped|released)([ \t]|$)/ {bad=1}
        END {exit !(n==1 && e==1 && !bad)}' &&
    printf '%s\n' "$m" | awk '
        /MEDIA SESSION SERVICE/ {service=1}
        /Record for full_user=0([^0-9]|$)/ {user=1}
        /^[ \t]*state=/ && !/state=PlaybackState [{]state=[012],/ {bad=1}
        /DUMP TIMEOUT|Permission Denial|TIMED OUT/ {bad=1}
        END {exit !(service && user && !bad)}'
}
undo() {
    owned "$marker" && supported && value || return 1
    if [ "$val" = 120000 ]; then
        device_config delete "$ns" "$key" >/dev/null || return 1
        sleep 1 || return 1
    fi
    ready && owned "$marker" && rmdir "$marker"
}
finish() {
    if [ "$pending" = yes ]; then
        if undo; then printf '%s\n' '已撤回 / Rolled back'
        else printf '%s\n' '需核对 / Verify recovery with check and restore'; fi
    fi
    if [ "$locked" = yes ] && owned "$lock"; then rmdir "$lock"; fi
}
main() {
    if [ "$1" = -- ]; then shift; fi
    [ "$#" -le 1 ] || fail 'check | early | restore'
    mode=${1-check}
    supported || fail 'M8T 1.76 Android 13 user 0 USB shell only'
    case "$mode" in
        check)
            if ready; then printf '%s\n' '原厂等待 / Stock 600000 ms'
            elif changed; then printf '%s\n' '缩短等待 / 120000 ms'
            else fail '其他配置或状态不可用 / Other configuration or unavailable'; fi
            if owned "$marker"; then printf '%s\n' '有恢复标记 / Restore marker present'; fi
            if [ -e "$lock" ] || [ -L "$lock" ]; then printf '%s\n' '锁定 / Lock present'; fi
            return 0 ;;
        early|restore) ;;
        *) fail 'check | early | restore' ;;
    esac
    mkdir "$lock" || fail '已有操作或遗留锁 / Locked'
    locked=yes
    trap finish 0
    trap 'exit 1' HUP INT TERM
    owned "$lock" || fail '锁权限异常 / Unsafe lock'
    if [ "$mode" = restore ]; then
        undo || fail '恢复未确认，检查标记与实际值 / Restore not confirmed'
        printf '%s\n' '已恢复 / Stock 600000 ms'
        return 0
    fi
    ready && quiet || fail '请确认原始配置且已停播 / Stock and idle required'
    mkdir "$marker" || fail '已有恢复标记 / Existing marker'
    owned "$marker" || fail '恢复标记异常 / Invalid marker'
    ready && quiet || { rmdir "$marker"; fail '状态已改变 / State changed'; }
    pending=yes
    device_config put "$ns" "$key" 120000 && sleep 1 && changed ||
        fail '应用失败 / Override failed'
    pending=no
    printf '%s\n' '已核对等待时间 / Verified 120000 ms'
}
main "$@" </dev/null 2>/dev/null
