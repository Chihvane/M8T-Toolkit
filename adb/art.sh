#!/system/bin/sh
# M8T Toolkit, Android 13. Run through adb -d shell -T sh -s -- ...
PATH=/system/bin:/system/xbin
export PATH
umask 077
set -f

apps='com.apple.android.music com.apple.android.music.classical com.aspiro.tidal com.spotify.music com.kugou.viper com.shanling.MusicApp com.tencent.qqmusic com.tencent.freemusic'
fail() { printf '停止 / STOP  %s\n' "$1"; exit 1; }
supported() {
    [ "$(id -u)" = 2000 ] &&
    [ "$(getprop ro.product.model)" = 'Shanling M8T' ] &&
    [ "$(getprop ro.product.device)" = Shanling_M8T ] &&
    [ "$(getprop ro.build.version.sdk)" = 33 ] &&
    [ "$(getprop ro.build.display.id)" = 1.76 ] &&
    [ "$(cmd activity get-current-user)" = 0 ]
}

# Explicit end marker catches failures on the left of a pipe even without pipefail.
stream() {
    "$@" && printf '\n__M8T_ART_END__\n'
}

# Return only validated metadata. Do not open APKs, profiles or private files.
inspect() {
    # Package manager supplies the primary code path first. System players may
    # use a vendor APK name. Never trust a split-only or foreign Dexopt entry.
    primary=$(stream cmd package path --user 0 "$1" | awk '
        /^__M8T_ART_END__$/ { done++; next }
        !NF { next }
        NF!=1 || $1!~/^package:\/.*[.]apk$/ { bad=1 }
        NR==1 { base=substr($1,9) }
        END { if (bad || done!=1 || !length(base)) exit 1; print base }
    ') || return 1
    stream dumpsys package "$1" | awk -v target="$1" -v primary="$primary" '
        /^__M8T_ART_END__$/ { done++; next }
        /DUMP TIMEOUT|Permission Denial|DUMP OF SERVICE .*TIMED OUT/ { bad=1 }
        $1=="Package" && $2=="[" target "]" {
            packages++; inside=1; column=match($0,/[^ \t]/); next
        }
        inside && NF && match($0,/[^ \t]/)<=column { inside=0 }
        # A following shared-UID section may repeat the same numeric userId.
        # It must never supply missing package fields or contradict the package.
        packages && !section && $1 ~ /^userId=/ {
            if (inside && !u) { u=1; uid=substr($1,8) }
            else if (!u || $1!="userId=" uid) bad=1
        }
        inside && $1 ~ /^versionCode=/ { vc++; code=substr($1,13) }
        inside && $1 ~ /^versionName=/ { vn++; name=substr($1,13); if (NF!=1) bad=1 }
        inside && $1 ~ /^lastUpdateTime=/ {
            updates++; date=substr($1,16); clock=$2
        }
        inside && $1=="User" && $2=="0:" && / installed=/ {
            users++; if ($0 !~ / installed=true( |$)/) bad=1
        }
        inside && $1=="User" && $2!="0:" && / installed=true( |$)/ { bad=1 }
        /^[ \t]*Dexopt state:[ \t]*$/ { section++; inside=0; dex=1; next }
        /^[ \t]*(BgDexopt state|Compiler stats):[ \t]*$/ { dex=0 }
        dex && $1 ~ /^\[/ {
            if ($1!="[" target "]" || NF!=1 || headers++ || paths) bad=1
            next
        }
        dex && $1=="path:" {
            if (headers!=1 || NF!=2 || (!paths && $2!=primary) || (paths && !abis) ||
                $2 !~ /[.]apk$/ || known[$2]++) bad=1
            paths++; abis=0; next
        }
        dex && ($1=="arm:" || $1=="arm64:" || /\[status=|\[Exception\]/) {
            if (!paths || ($1!="arm:" && $1!="arm64:") ||
                $2 !~ /^\[status=[a-z0-9-]+\]$/ || $3 !~ /^\[reason=[a-zA-Z0-9._-]+\]$/ ||
                NF!=3 || seen[paths,$1]++) bad=1
            value=substr($2,9,length($2)-9)
            if (value !~ /^(verify|speed-profile|speed|everything|quicken|run-from-apk|run-from-apk-fallback)$/) value="unknown"
            if (!states) mode=value
            if (mode!=value) mode="mixed"
            states++; abis++
        }
        END {
            if (done!=1 || bad || packages!=1 || u!=1 || uid !~ /^[0-9]+$/ ||
                length(uid)>6 || uid+0<10000 || uid+0>=100000 || users!=1 ||
                vc!=1 || code !~ /^[0-9]+$/ || length(code)>19 ||
                vn!=1 || name !~ /^[0-9][a-zA-Z0-9_.+-]*$/ || length(name)>48 ||
                updates!=1 || date !~ /^[0-9]+-[0-9]+-[0-9]+$/ ||
                clock !~ /^[0-9]+:[0-9]+:[0-9]+$/ || section!=1 || headers!=1 || !paths || !abis) exit 1
            print name,code,uid,date,clock,paths,states,mode
        }
    '
}

load_package() {
    info=$(inspect "$1") || return 1
    set -- $info
    [ "$#" = 8 ] || return 1
    version=$1
    code=$2
    appuid=$3
    identity="$1 $2 $3 $4 $5 $6 $7"
    mode=$8
}

no_install() {
    stream dumpsys package installs | awk '
        /^__M8T_ART_END__$/ { done++; next }
        /DUMP TIMEOUT|Permission Denial|TIMED OUT/ { bad=1 }
        /^[ \t]*Active install sessions:[ \t]*$/ { active++; openblock=1; next }
        /^[ \t]*Finalized install sessions:[ \t]*$/ {
            if (!openblock) bad=1
            closed++; openblock=0; next
        }
        openblock && NF { bad=1 }
        END { exit !(done==1 && active==1 && closed==1 && !bad) }
    '
}

idle_processes() {
    installers=$(stream ps -A -o UID,NAME | awk -v id="$appuid" -v pkg="$target" '
        /^__M8T_ART_END__$/ { done++; next }
        NR==1 { header=($1=="UID" && $2=="NAME"); next }
        !NF { next }
        $1 !~ /^[0-9]+$/ || NF<2 { bad=1 }
        $1==1000 && $2=="system_server" { systemok=1 }
        $1==id || $2==pkg || index($2,pkg ":")==1 { bad=1 }
        $2 ~ /^(dex2oat(d)?(32|64)?|profman|installd:.+)$/ { bad=1 }
        $2=="packageinstaller" || $2 ~ /[.]packageinstaller(:|$)/ { cached[$1]=1 }
        END {
            if (!(done==1 && header && systemok && !bad)) exit 1
            for (k in cached) print k
        }
    ') || return 1
    # A cached, empty installer process may persist on the stock launcher.
    # The separate install-session gate still has to be empty.
    for installer in $installers; do
        state=$(cmd activity get-uid-state "$installer") || return 1
        [ "$state" = '19 (CACHED_EMPTY)' ] || return 1
    done
}

quiet_audio() {
    stream dumpsys audio | awk '
        /^__M8T_ART_END__$/ { done++; next }
        /^  players:[ \t]*$/ { sections++; current=1; next }
        current && /^  ducked players/ { endblock++; current=0; next }
        current && NF && !/state:(idle|paused|stopped|released)([ \t]|$)/ { bad=1 }
        /DUMP TIMEOUT|Permission Denial|TIMED OUT/ { bad=1 }
        END { exit !(done==1 && sections==1 && endblock==1 && !bad) }
    ' &&
    stream dumpsys media_session | awk '
        /^__M8T_ART_END__$/ { done++; next }
        /MEDIA SESSION SERVICE/ { service=1 }
        /Record for full_user=0([^0-9]|$)/ { user=1 }
        /^[ \t]*state=/ && !/state=PlaybackState [{]state=[012],/ { bad=1 }
        /DUMP TIMEOUT|Permission Denial|TIMED OUT/ { bad=1 }
        END { exit !(done==1 && service && user && !bad) }
    '
}

cool() {
    stream dumpsys thermalservice | awk '
        /^__M8T_ART_END__$/ { done++; next }
        $1=="Thermal" && $2=="Status:" { levels++; if ($3!="0") bad=1 }
        /mName=skin[,}]/ {
            skin++; sub(/^.*mValue=/,""); sub(/,.*/,"")
            if ($0 !~ /^[0-9]+([.][0-9]+)?$/ || $0+0<5 || $0+0>35) bad=1
        }
        END { exit !(done==1 && levels==1 && skin && !bad) }
    ' &&
    stream dumpsys battery | awk '
        /^__M8T_ART_END__$/ { done++; next }
        $1=="level:" { level++; if ($2 !~ /^[0-9]+$/ || $2+0<40 || $2+0>100) bad=1 }
        $1=="temperature:" { temp++; if ($2 !~ /^[0-9]+$/ || $2+0<50 || $2+0>350) bad=1 }
        END { exit !(done==1 && level==1 && temp==1 && !bad) }
    '
}

room() {
    stream stat -f -c '%a %S' /data | awk '
        /^__M8T_ART_END__$/ { done++; next }
        NF {
            lines++
            if (NF==2 && $1 ~ /^[0-9]+$/ && length($1)<=10 && $2=="4096" &&
                $1*4096>=5368709120) ok++
        }
        END { exit !(done==1 && lines==1 && ok==1) }
    ' &&
    awk '$1=="MemAvailable:" && $2 ~ /^[0-9]+$/ && $2+0>=1572864 && $3=="kB" { ok++ }
         END { exit !(ok==1) }' /proc/meminfo
}

guard() {
    supported || fail '设备身份变化 / Device or user changed'
    load_package "$target" && [ "$identity" = "$original" ] && [ "$mode" = verify ] ||
        fail '版本、安装记录或编译状态变化 / Package changed'
    cool || fail '温控、电量或读数不合要求 / Temperature or battery check failed'
    room || fail '空间或内存不足，或无法核验 / Storage or memory check failed'
    no_install || fail '安装会话忙或无法核验 / Install sessions busy or unknown'
    quiet_audio || fail '音频或媒体会话忙或无法核验 / Playback active or unknown'
    idle_processes || fail '应用、安装器或编译器在运行，或无法核验 / Process check failed'
}

main() {
    if [ "$1" = -- ]; then shift; fi
    action=$1
    if [ "$#" = 0 ]; then action=check; fi
    if [ "$action" = check ] && [ "$#" -le 1 ]; then
        supported || fail '仅限 Shanling M8T 1.76 · SDK 33 · user 0 · shell UID 2000'
        printf '%s\n' '只读 / READ ONLY  ·  ART'
        for package in $apps; do
            if load_package "$package"; then
                printf '%s  version=%s  code=%s  ART=%s\n' "$package" "$version" "$code" "$mode"
            else
                printf '%s  未安装或信息不完整 / Absent or unverified\n' "$package"
            fi
        done
        return 0
    fi
    [ "$action" = optimize ] && [ "$#" = 2 ] || fail 'check | optimize <package>'
    target=$2
    allowed=no
    for package in $apps; do
        if [ "$target" = "$package" ]; then allowed=yes; fi
    done
    [ "$allowed" = yes ] || fail '不在支持名单内 / Package not supported'
    supported || fail '仅限 Shanling M8T 1.76 · SDK 33 · user 0 · shell UID 2000'
    load_package "$target" || fail '应用未安装或编译信息不完整 / Package unverified'
    printf '%s  version=%s  code=%s  ART=%s\n' "$target" "$version" "$code" "$mode"
    [ "$mode" = verify ] || fail '只接受全部为 verify 的应用 / All records must be verify'
    original=$identity
    guard
    sleep 2 || fail '等待中断 / Interrupted'
    guard
    printf '%s\n' '仅请求一次，不能保证还原原编译文件 / One request. Original artifacts may change.'
    response=$(cmd package compile -m speed-profile --check-prof true "$target") ||
        fail '系统请求失败，请只读复查 / Compile failed. Recheck.'
    [ "$response" = Success ] || fail '返回信息异常，请只读复查 / Unexpected response. Recheck.'
    supported && load_package "$target" && [ "$identity" = "$original" ] && no_install ||
        fail '无法确认执行后的版本及安装状态，请复查 / Post-check failed. Recheck.'
    case "$mode" in
        speed-profile) printf '%s\n' '已核对 / VERIFIED  ART=speed-profile' ;;
        verify) printf '%s\n' '跳过 / SKIPPED  ART=verify，可能无可用画像 / No promotion observed. A profile may be unavailable.' ;;
        *) fail '编译状态异常，停止且不重试 / Unexpected ART state. Check manually.' ;;
    esac
}

main "$@" </dev/null 2>/dev/null
