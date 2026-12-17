#!/system/bin/sh
# SPDX-License-Identifier: MIT
# Shanling M8T 1.76 only. Default is a read-only eligibility check.
PATH=/system/bin
export PATH
export LC_ALL=C
set -f
stop() { printf 'STOP  %s\n' "$1"; exit 2; }
[ "$#" -ge 1 ] || stop 'Use check PLAYER or return-audio-ready PLAYER.'
case "$1" in
    check|return-audio-ready) mode=$1 ;;
    *) stop 'Unknown operation.' ;;
esac
[ "$#" -eq 2 ] || stop 'Specify one player. No extra arguments.'
case "$2" in
    settings) pkg=com.android.settings ;;
    toolkit) pkg=org.m8tcommunity.smooth ;;
    qq) pkg=com.tencent.qqmusic ;;
    apple) pkg=com.apple.android.music ;;
    classical) pkg=com.apple.android.music.classical ;;
    tidal) pkg=com.aspiro.tidal ;;
    spotify) pkg=com.spotify.music ;;
    shanling) pkg=com.shanling.MusicApp ;;
    viper) pkg=com.kugou.viper ;;
    lite) pkg=com.tencent.freemusic ;;
    *) stop 'Use settings, toolkit, qq, apple, classical, tidal, spotify, shanling, viper or lite.' ;;
esac
[ "$(id -u)" = 2000 ] && [ "$(getprop ro.product.model)" = 'Shanling M8T' ] &&
[ "$(getprop ro.product.device)" = Shanling_M8T ] &&
[ "$(getprop ro.build.version.sdk)" = 33 ] &&
[ "$(getprop ro.build.display.id)" = 1.76 ] &&
[ "$(cmd activity get-current-user)" = 0 ] || stop 'Requires the M8T 1.76 owner and Android USB shell.'

stream() { "$@" 2>/dev/null && printf '\n__END_M8T__\n'; }

# Exactly one inactive full-screen task, a single live launcher activity.
# No recents history, URLs, window titles or task identifiers leave Android.
candidate() {
    stream dumpsys activity activities | awk -v pkg="$pkg" -v icon="$icon" '
    /Permission Denial|DUMP TIMEOUT|TIMED OUT/ { bad=1 }
    $0=="__END_M8T__" { done++; next }
    $1=="*" && $2~/^Task[{]/ {
        current=0
        task=$3
        sub(/^#/,"",task)
        normal=($4=="type=standard")
        valid=(normal && $3~/^#[1-9][0-9]*$/ && length(task)<10 &&
            / U=0 / && / visible=false / && / visibleRequested=false / &&
            / mode=fullscreen / && / sz=1[}]/ && !/ rootTaskId=/)
        next
    }
    $1=="*" && $2=="Hist" {
        current=0
        if (!normal || index($6,pkg "/")!=1) next
        count++
        if (!valid || $3!="#0:" || $4!~/^ActivityRecord[{][0-9a-f]+$/ ||
            $5!="u0" || $6!=icon "}" || $7!="t" task "}") bad=1
        id=task; current=1
        next
    }
    current && $1~/^app=/ {
        split($2,part,":"); split(part[2],name,"/")
        if ($1!~/^app=ProcessRecord[{]/ || part[1]!~/^[1-9][0-9]*$/ || name[1]!=pkg) bad=1
        pid=part[1]; live++
    }
    current && $1~/^mActivityComponent=/ {
        if (index($1,"mActivityComponent=" pkg "/")!=1) bad=1
        owner++
    }
    current && $1=="state=STOPPED" && / stopped=true / && / finishing=false/ { stopped++ }
    current && $1=="mAppStopped=true" { inactive++; current=0 }
    END {
        if (bad || done!=1 || count!=1 || live!=1 || owner!=1 || stopped!=1 || inactive!=1) exit 1
        print id,pid
    }'
}

unlocked() {
    stream dumpsys window policy | awk '
        $0=="__END_M8T__" { done++ }
        $1~/^showing=/ { n++; if ($1!="showing=false") bad=1 }
        $1~/^inputRestricted=/ { i++; if ($1!="inputRestricted=false") bad=1 }
        $1~/^screenState=/ { s++; if ($1!="screenState=SCREEN_STATE_ON") bad=1 }
        /Permission Denial|DUMP TIMEOUT|TIMED OUT/ { bad=1 }
        END { if (bad || done!=1 || n!=1 || s!=1 || i!=1) exit 1 }'
}

# Validate both task ownership and the app that would actually come forward.
top_matches() {
    stream cmd activity stack list | awk -v id="$task" -v full="$full" -v state="$1" '
        $0=="__END_M8T__" { done++ }
        $1=="taskId=" id ":" {
            hits++
            if ($2!=full || $4!="userId=0" || $5!="visible=" state ||
                $6!="topActivity=ComponentInfo{" full "}") bad=1
        }
        /Permission Denial|DUMP TIMEOUT|TIMED OUT/ { bad=1 }
        END { if (done!=1 || hits!=1 || bad) exit 1 }'
}

icon=$(cmd package resolve-activity --user 0 --brief -a android.intent.action.MAIN \
    -c android.intent.category.LAUNCHER "$pkg" 2>/dev/null | tail -1)
case "$icon" in
    "$pkg"/.*) full="$pkg/$pkg${icon#*/}" ;;
    "$pkg"/"$pkg".*) full="$icon" ;;
    *) stop 'No unambiguous launcher entry.' ;;
esac
case "$full" in *[!a-zA-Z0-9._/$]*) stop 'Unexpected component.' ;; esac
pair=$(candidate) || stop 'No single live background task at the launcher entry. Use the original app icon.'
set -- $pair
[ "$#" -eq 2 ] || stop 'Unexpected task.'
task=$1
pid=$2
[ "$(pidof "$pkg")" = "$pid" ] || stop 'Process changed.'
if [ "$mode" = check ]; then
    top_matches false || stop 'Task changed.'
    printf 'Eligible  %s  (read only, unlock before switching)\n' "$pkg"
    exit 0
fi
unlocked || stop 'Unlock the M8T and keep its display on.'
[ "$(cmd activity get-current-user)" = 0 ] &&
[ "$(pidof "$pkg")" = "$pid" ] && top_matches false || stop 'Target changed. Nothing requested.'
am task focus "$task" >/dev/null 2>&1 || stop 'Task request failed. Check the device.'
sleep 0.4
[ "$(pidof "$pkg")" = "$pid" ] && top_matches true ||
    stop 'Request sent but visibility unconfirmed. Check the M8T. No retry.'
printf 'Visible  %s\n' "$pkg"
