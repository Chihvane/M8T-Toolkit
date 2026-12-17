#!/system/bin/sh
# SPDX-License-Identifier: MIT
# M8T 1.76 / SoC 394. Run using adb shell sh -s < m8t-check.sh
# No writes. All filtering and aggregation happen on Android.
PATH=/system/bin
export PATH
export LC_ALL=C
unsupported() { echo 'STOP unsupported device, firmware or shell'; exit 2; }
[ "$(id -u)" = 2000 ] || unsupported
[ "$(getprop ro.product.model)" = 'Shanling M8T' ] || unsupported
[ "$(getprop ro.product.device)" = Shanling_M8T ] || unsupported
[ "$(getprop ro.build.version.sdk)" = 33 ] || unsupported
[ "$(getprop ro.build.display.id)" = 1.76 ] || unsupported
[ "$(cat /sys/devices/soc0/soc_id 2>/dev/null)" = 394 ] || unsupported
[ "$(uname -r | cut -d- -f1)" = 5.15.137 ] || unsupported
[ "$(cmd activity get-current-user)" = 0 ] || unsupported
[ "$(getconf CLK_TCK)" = 100 ] || unsupported
echo 'M8T-check 1.0 / Android 13 / firmware 1.76 / SoC 394'
match_file() {
    digest=$(sha256sum "$2" 2>/dev/null | cut -d ' ' -f 1)
    if [ -z "$digest" ]; then echo "$1 unknown"
    elif [ "$digest" = "$3" ]; then echo "$1 reference"
    else echo "$1 different"; fi
}
match_file power_binary /vendor/bin/hw/android.hardware.power-service 4db8e3661d9d02b451ea54b1a0d8756763d321ba45c7161a3e89fdaed1b742ac
match_file perf_target /vendor/etc/perf/targetresourceconfigs.xml a373e0a46f2a58f8d124768f3fb2c5447e281208ba6e4c09e5d73e6de5206557
match_file perf_common /vendor/etc/perf/commonresourceconfigs.xml 64f97b3155929257862413708f9ae16829af932411ed086e3329fe7027c49a7c
match_file perf_boost /vendor/etc/perf/perfboostsconfig.xml c30f19b962ce0a524438214685226ab87fba86dc0cc6782a5efe64295f113f36
node() {
    if [ -e "$2" ]; then echo "$1 visible"; else echo "$1 unavailable"; fi
}
node ddr_legacy /sys/class/devfreq/soc:qcom,cpu-cpu-ddr-bw/min_freq
node ddr_v2_reference /sys/devices/system/cpu/bus_dcvs/DDR/19091000.qcom,bwmon-ddr/min_freq
node ddr_v2_board /sys/devices/system/cpu/bus_dcvs/DDR/1b8e200.qcom,bwmon-ddr/min_freq
node lpm_bias /sys/module/lpm_levels/parameters/bias_hyst
node cpu_old /sys/module/msm_performance/parameters/cpu_min_freq
node cpu_board /sys/kernel/msm_performance/parameters/cpu_min_freq
dumpsys activity settings 2>/dev/null | awk -F= '
/^[ \t]*use_freezer=(true|false)$/ {f=$2; flags++}
/^[ \t]*freeze_debounce_timeout=[0-9]+$/ {t=$2; delays++}
END {
    if (flags==1 && delays==1) print "freezer",f,"timeout_ms",t
    else print "freezer unknown"
    if (delays==1 && t=="120000") {
        print "WARNING 120000 ms may interrupt playback services. The value alone cannot identify its source."
        print "Use cache-check to verify the toolkit marker and override. See adb/CACHE.md. No changes made."
    }
}'
# Emit counters only. No serial, raw lines, time stamps, package IDs or paths.
perf=$(pidof vendor.qti.hardware.perf-hal-service 2>/dev/null)
case "$perf" in ''|*[!0-9]*) echo 'performance_events unknown';;
*) logcat -d -b main -b system -v epoch -s ANDR-PERF-UTIL:V ANDR-PERF-OPTSHANDLER:V ANDR-PERF-RESOURCEQS:V 2>/dev/null | tail -n 600 |
   awk -v pid="$perf" '
     $2==pid && $4~/^[EW]$/ && $5~/^ANDR-PERF-(UTIL|OPTSHANDLER|RESOURCEQS):$/ {
       n++
       if (/Failed to apply optimization( here)? \[6, *0\]$/) d++
       if (/Failed to apply optimization( here)? \[1, *2\]$/) b++
       if (/Failed to apply optimization( here)? \[2, *[01]\]$/) c++
       if (/Failed to read \/sys\/class\/devfreq\/soc:qcom,cpu-cpu-ddr-bw\/min_freq$/) r++
       if (/Failed to read \/sys\/module\/lpm_levels\/parameters\/bias_hyst$/) l++
       if (/Resource with major=11, minor=0 not supported$/) u++
       if (/Perflock resource combined group up\/down migrate not supported$/) g++
     }
     END {if (n) print "performance_events",n,"ddr_apply_fail",d+0,"ddr_read_fail",r+0,"bias_apply_fail",b+0,"bias_read_fail",l+0,"cpu_apply_fail",c+0,"unsupported_11",u+0,"group_unsupported",g+0;else print "performance_events unknown"}';;
esac
snapshot() {
    awk '{print "U",$1}' /proc/uptime
    for key in cpu io memory; do
        awk -v k="$key" '/^some / && $NF~/^total=[0-9]+$/ {print "P",k,substr($NF,7)}' "/proc/pressure/$key" 2>/dev/null
    done
    ps -A -o PID,NAME | awk '
    $1~/^[0-9]+$/ {
        name=$2
        sub(/:.*/, "", name)
        if (name=="com.tencent.qqmusic") group="qqmusic"
        else if (name=="com.tencent.freemusic") group="qq_lite"
        else if (name=="com.shanling.MusicApp") group="shanling"
        else if (name=="com.apple.android.music") group="apple"
        else if (name=="com.apple.android.music.classical") group="classical"
        else if (name=="com.aspiro.tidal") group="tidal"
        else if (name=="com.spotify.music") group="spotify"
        else if (name=="com.kugou.viper") group="viper"
        else if (name=="com.tencent.android.qqdownloader" || name=="com.apkpure.aegon") group="stores"
        else if (name=="system_server" || name=="surfaceflinger" || name=="com.android.systemui" ||
                 name=="com.android.launcher3" || name=="audioserver") group="core_ui_audio"
        else next
        file="/proc/" $1 "/stat"
        if ((getline raw < file)>0) {
            sub(/^[0-9]+ \(.*\) /,"",raw)
            if (split(raw,f," ")>=20 && f[12]~/^[0-9]+$/ && f[13]~/^[0-9]+$/ && f[20]~/^[0-9]+$/)
                print "A",group,$1,f[20],f[12]+f[13]
        }
        close(file)
    }'
}
echo 'Sampling for 12 seconds...'
{ snapshot; sleep 12; snapshot; } | awk '
    $1=="U" {j++; t[j]=$2}
    $1=="P" {p[j,$2]=$3}
    $1=="A" {
        k=$2 ":" $3 ":" $4
        if (j==1) {start[k]=$5; next}
        if (k in start && $5>=start[k]) {count[$2]++; delta[$2]+=$5-start[k]; delete start[k]}
        else changes++
    }
    END {
        dt=t[2]-t[1]
        if (j!=2 || dt<11.9 || dt>18) {print "sample invalid";exit 3}
        printf "interval_s %.2f\n",dt
        split("cpu io memory",keys," ")
        for (i=1;i<=3;i++) {
            x=keys[i]; us=p[2,x]-p[1,x]
            if (p[1,x]!="" && p[2,x]!="" && us>=0 && us<=dt*1010000)
                printf "pressure_some_pct %s %.2f\n",x,us/dt/10000
            else print "pressure_some_pct",x,"unknown"
        }
        for (k in start) changes++
        for (g in count) printf "one_core_pct %s %.2f processes %d\n",g,delta[g]/dt,count[g]
        print "unpaired_observations",changes+0
        if (!count["core_ui_audio"]) {print "sample invalid";exit 3}
        print "sample complete"
    }'
