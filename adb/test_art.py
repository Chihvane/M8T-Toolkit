"""Offline ART guard tests with a synthetic shell. No device, ADB, or temp files."""
from pathlib import Path
import os
import shutil
import subprocess
import unittest

SHELL = (Path(os.environ['ProgramFiles']) / 'Git/bin/bash.exe'
         if os.name == 'nt' else Path(shutil.which('sh') or '/bin/sh'))
APP = 'com.spotify.music'
APPS = ('com.apple.android.music', 'com.apple.android.music.classical', 'com.aspiro.tidal',
        'com.spotify.music', 'com.kugou.viper', 'com.shanling.MusicApp',
        'com.tencent.qqmusic', 'com.tencent.freemusic')
SOURCE = Path(__file__).with_name('art.sh').read_bytes()
MOCK = r"""
unset response
id() { echo "$m_uid"; }
getprop() {
    case "$1" in
        ro.product.model) echo "$m_model" ;;
        ro.product.device) echo "$m_device" ;;
        ro.build.version.sdk) echo "$m_api" ;;
        ro.build.display.id) echo "$m_firmware" ;;
        *) return 2 ;;
    esac
}
cmd() {
    if [ "$*" = 'activity get-current-user' ]; then echo "$m_user"; return; fi
    if [ "$1 $2 $3 $4" = 'package path --user 0' ]; then
        if [ "$fault" = no_path ]; then return 1; fi
        echo 'package:/example/private-not-for-output/base.apk'
        return 0
    fi
    if [ "$*" = 'activity get-uid-state 10026' ]; then
        if [ "$fault" = uid_failed ]; then return 1; fi
        if [ "$fault" = installer ]; then echo '2 (TOP)'; else echo '19 (CACHED_EMPTY)'; fi
        return 0
    fi
    echo "CALL $*" >&2
    case "$fault" in
        refused) echo failure-not-for-output; return 1 ;;
        wrong_reply) echo failure-not-for-output ;;
        *) echo Success ;;
    esac
}
sleep() { [ "$1" = 2 ] || return 1; second=yes; }
stat() {
    [ "$*" = '-f -c %a %S /data' ] || return 1
    echo "$m_free $m_block"
    if [ "$fault" = stat_duplicate ]; then echo "$m_free $m_block"; fi
}
ps() {
    [ "$*" = '-A -o UID,NAME' ] || return 1
    if [ "$fault" != no_header ]; then echo ' UID NAME'; fi
    if [ "$fault" != no_system ]; then echo '1000 system_server'; fi
    echo '12345 com.other.music'
    echo '10026 com.android.packageinstaller'
    case "$fault" in
        running) echo "10111 $target" ;;
        service) echo "99099 $target:player" ;;
        other_name) echo '10111 something.else' ;;
        dex) echo '10123 dex2oat64' ;;
        ps_failed) return 1 ;;
        launch_late) if [ "$second" = yes ]; then echo "10111 $target"; fi ;;
    esac
    return 0
}
dumpsys() {
    case "$1 $2" in
        'package installs')
            echo 'Active install sessions:'
            if [ "$fault" = active ]; then echo 'Session 42:'; fi
            if [ "$fault" = truncated ]; then return 0; fi
            if [ "$fault" = post_install ] && [ "$response" = Success ]; then echo 'Session 43:'; fi
            echo 'Finalized install sessions:'
            echo 'Historical install sessions:'
            echo '  private-not-for-output'
            ;;
        'package '*)
            if [ "$fault" = absent ]; then echo 'Unable to find package'; return 0; fi
            version=9.2.3
            mode="$m_art"
            code=12345
            if [ "$second" = yes ] && [ "$fault" = pre_upgrade ]; then code=12346; fi
            if [ "$second" = yes ] && [ "$fault" = pre_art ]; then mode=speed-profile; fi
            if [ "$response" = Success ]; then
                mode="$m_post"
                if [ "$fault" = post_upgrade ]; then version=9.2.4; fi
                if [ "$fault" = post_code ]; then code=12346; fi
            fi
            echo "  Package [$2] (01a):"
            if [ "$fault" != no_primary_uid ]; then echo '    userId=10111'; fi
            echo "    versionCode=$code minSdk=24 targetSdk=36"
            echo "    versionName=$version"
            echo '    lastUpdateTime=2030-04-03 21:01:30'
            if [ "$fault" != wrong_user ]; then echo '    User 0: installed=true'; fi
            echo '    User 0:'
            if [ "$fault" = other_user ]; then echo '    User 10: installed=true'; fi
            echo 'Shared users:'
            echo '  SharedUser [test] (abcd):'
            if [ "$fault" = other_uid ]; then echo '    userId=10999'; else echo '    userId=10111'; fi
            echo 'Dexopt state:'
            if [ "$fault" = wrong_dex ]; then echo '  [com.other]'; else echo "  [$2]"; fi
            if [ "$fault" = duplicate_dex ]; then echo "  [$2]"; fi
            if [ "$fault" = split_only ]; then
                echo '    path: /example/split.apk'
            else
                echo '    path: /example/private-not-for-output/base.apk'
            fi
            if [ "$fault" != missing_status ]; then
                echo "      arm64: [status=$mode] [reason=vdex]"
            fi
            case "$fault" in
                mixed) echo '      arm: [status=speed] [reason=install]' ;;
                split) echo '    path: /example/split.apk'
                       echo '      arm64: [status=speed-profile] [reason=install]' ;;
                split_ok) echo '    path: /example/split.apk'
                          echo "      arm64: [status=$mode] [reason=install]" ;;
                partial) echo '    path: /example/split.apk' ;;
                unknown) echo '      arm: [Exception]: failed' ;;
                duplicate) echo '      arm64: [status=verify] [reason=vdex]' ;;
                malformed) echo '      arm: [status=???]' ;;
                failed_dump) return 2 ;;
            esac
            echo '  BgDexopt state:'
            ;;
        'thermalservice ')
            echo "Thermal Status: $m_thermal"
            if [ "$fault" != no_skin ]; then
                echo "Temperature{mValue=$m_skin, mType=3, mName=skin, mStatus=0}"
            fi
            ;;
        'battery ')
            echo "  level: $m_level"
            echo "  temperature: $m_batt"
            ;;
        'audio ')
            echo '  players:'
            echo '  piid:54 state:paused attr:private-not-for-output'
            if [ "$fault" = audio ]; then echo '  piid:56 state:started'; fi
            if [ "$fault" = audio_unknown ]; then echo '  piid:56 state:unknown'; fi
            if [ "$fault" != audio_partial ]; then echo '  ducked players piids:'; fi
            echo '  history player state:started'
            ;;
        'media_session ')
            echo 'MEDIA SESSION SERVICE (dumpsys media_session)'
            if [ "$fault" != no_session ]; then echo 'Record for full_user=0'; fi
            echo "      state=PlaybackState {state=$m_session, metadata=private-not-for-output}"
            ;;
        *) return 99 ;;
    esac
}
"""


class Guards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if b'\r' in SOURCE:
            raise AssertionError('Android shell scripts require LF')
        cls.source = SOURCE.decode('utf-8')
        for old, new in (
            ('PATH=/system/bin:/system/xbin', 'PATH=/usr/bin:/bin'),
            ('    awk \'$1=="MemAvailable:"', '    echo "MemAvailable: $m_mem kB" | awk \'$1=="MemAvailable:"'),
            (' /proc/meminfo', ''),
            ('main "$@" </dev/null 2>/dev/null', MOCK + '\nmain "$@" </dev/null'),
        ):
            if cls.source.count(old) != 1:
                raise AssertionError('Mock injection point changed')
            cls.source = cls.source.replace(old, new)

    def run_script(self, *args, ok=True, writes=0, **flags):
        env = dict(os.environ)
        for k in ('BASH_ENV', 'ENV', 'second'):
            env.pop(k, None)
        env.update(m_model='Shanling M8T', m_device='Shanling_M8T', m_uid='2000',
                   m_user='0', m_api='33', m_firmware='1.76', m_art='verify',
                   m_post='speed-profile', m_level='81', m_batt='265', m_skin='31.1',
                   m_thermal='0', m_mem='3180000', m_free='23074875', m_block='4096',
                   m_session='2', fault='')
        env.update(flags)
        proc = subprocess.run([str(SHELL), '-s', '--', *args], input=self.source.encode('utf-8'),
                              env=env, capture_output=True, timeout=25)
        text = proc.stdout.decode('utf-8', 'replace')
        errors = proc.stderr.decode('utf-8', 'replace').splitlines()
        self.assertEqual(proc.returncode, 0 if ok else 1, (flags, text, errors))
        self.assertNotIn('not-for-output', text)
        expected = (['CALL package compile -m speed-profile --check-prof true ' + args[-1]]
                    if writes else [])
        self.assertEqual(errors, expected)
        return text

    def test_read_only(self):
        for params in [(), ('check',), ('--', 'check')]:
            result = self.run_script(*params)
            self.assertEqual(result.count('ART=verify'), 8)
            for app in APPS:
                self.assertIn(app + ' ', result)
        self.assertEqual(self.run_script('check', fault='absent').count('Absent or unverified'), 8)

    def test_explicit_arguments(self):
        for args in [('check', APP), ('baseline',), ('optimize',), ('optimize', ''),
                     ('optimize', 'com.example'), ('optimize', APP, APP),
                     ('optimize', '-a'), ('optimize', APP + ' -f'), ('optimize', '*')]:
            self.run_script(*args, ok=False)

    def test_identity(self):
        for key, value in [('m_uid', '0'), ('m_user', '10'), ('m_api', '34'), ('m_device', 'M8T'),
                           ('m_model', 'Other M8T'), ('m_firmware', '1.77')]:
            self.run_script('optimize', APP, ok=False, **{key:value})

    def test_primary_identity(self):
        for fault in ('no_path', 'wrong_dex', 'duplicate_dex', 'split_only'):
            self.run_script('optimize', APP, ok=False, fault=fault)

    def test_existing_art(self):
        for state in ('speed-profile', 'speed', 'quicken', 'unknown', 'everything'):
            self.run_script('optimize', APP, ok=False, m_art=state)
        for issue in ('absent','mixed','split','partial','missing_status','malformed','duplicate',
                      'failed_dump','unknown','wrong_user','other_user','no_primary_uid',
                      'other_uid','pre_upgrade','pre_art'):
            self.run_script('optimize', APP, ok=False, fault=issue)

    def test_unavailable_or_busy(self):
        for issue in ('running','other_name','service','dex','installer','active','truncated',
                      'no_header','no_system','ps_failed','launch_late','audio','audio_partial',
                      'audio_unknown','no_session','no_skin','stat_duplicate','uid_failed'):
            with self.subTest(issue=issue):
                self.run_script('optimize', APP, ok=False, fault=issue)
        for key,value in [('m_thermal','1'), ('m_skin','36'), ('m_batt','370'), ('m_level','10'),
                          ('m_mem','250000'), ('m_free','1100000'), ('m_session','3'),
                          ('m_session','6'), ('m_skin','NaN'), ('m_block','unknown')]:
            self.run_script('optimize', APP, ok=False, **{key:value})

    def test_success_and_skip(self):
        text = self.run_script('optimize', APP, writes=1)
        self.assertIn('VERIFIED', text)
        self.assertIn('SKIPPED', self.run_script('optimize', APP, writes=1, m_post='verify'))
        text = self.run_script('optimize', APPS[0], writes=1, fault='split_ok')
        self.assertIn('VERIFIED', text)

    def test_no_retry_on_failure(self):
        for issue in ('refused','wrong_reply','post_upgrade','post_code','post_install'):
            text = self.run_script('optimize', APP, ok=False, writes=1, fault=issue)
            self.assertNotIn('VERIFIED', text)
        self.run_script('optimize', APP, ok=False, writes=1, m_post='speed')


if __name__ == '__main__':
    unittest.main()
