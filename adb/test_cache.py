"""Run the actual shell control flow with fake Android services, locks and values."""
import os
from pathlib import Path
import shutil
import subprocess
import unittest

SHELL = (Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt"
         else Path(shutil.which("sh") or "/bin/sh"))
FAKE = r"""
v=$init
live=$expect
created=$owned_by_us
busy=no
id() { echo 2000; }
getprop() {
    case "$1" in
        ro.product.model) echo 'Shanling M8T' ;;
        ro.product.device) echo Shanling_M8T ;;
        ro.build.version.sdk) echo 33 ;;
        ro.build.display.id) echo "$fw" ;;
    esac
}
cmd() { echo 0; }
sleep() { :; }
dumpsys() {
    case "$1" in
        activity) echo "use_freezer=$enabled"; echo "freeze_debounce_timeout=$live" ;;
        audio) echo '  players:'; echo "  piid:1 state:$sound"; echo '  ducked players piids:' ;;
        media_session) echo 'MEDIA SESSION SERVICE'; echo 'Record for full_user=0'
                       echo "  state=PlaybackState {state=$media, position=1}" ;;
    esac
}
device_config() {
    [ "$2" = activity_manager_native_boot ] || return 1
    if [ "$1" != list ] && [ "$3" != freeze_debounce_timeout ]; then return 1; fi
    case "$1" in
        get) echo "$v" ;;
        list)
            if [ "$fault" = read_error ]; then return 1; fi
            if [ "$v" != null ] || [ "$fault" = literal ]; then echo "freeze_debounce_timeout=$v"; fi ;;
        put)
            echo "PUT $4"
            if [ "$fault" = denied ]; then return 1; fi
            v=$4
            if [ "$fault" != stale ]; then live=$4; fi ;;
        delete)
            echo DELETE >&2
            if [ "$fault" = nodelete ]; then return 1; fi
            v=null; live=600000 ;;
    esac
}
owned() {
    case "$1" in
        "$lock") [ "$busy" = yes ] ;;
        "$marker") [ "$created" = yes ] ;;
        *) return 1 ;;
    esac
}
mkdir() {
    case "$1" in
        "$lock") [ "$fault" != lock ] || return 1; busy=yes ;;
        "$marker") [ "$created" = no ] || return 1; created=yes ;;
        *) return 1 ;;
    esac
}
rmdir() {
    case "$1" in
        "$lock") busy=no ;;
        "$marker") created=no; echo RELEASE ;;
        *) return 1 ;;
    esac
}
"""


class Cache(unittest.TestCase):
    def invoke(self, *args, ok=True, **kwargs):
        source = Path(__file__).with_name("cache.sh").read_bytes()
        self.assertNotIn(b"\r",source)
        src = source.decode().replace("PATH=/system/bin:/system/xbin","PATH=/usr/bin:/bin")
        end = 'main "$@" </dev/null 2>/dev/null'
        self.assertEqual(src.count(end),1)
        src = src.replace(end, FAKE+'\nmain "$@" </dev/null')
        env = dict(os.environ, init="null", expect="600000", enabled="true",
                   fw="1.76", owned_by_us="no", fault="", sound="paused", media="2")
        for key in ("ENV","BASH_ENV"):
            env.pop(key,None)
        env.update(kwargs)
        result = subprocess.run([str(SHELL),"-s","--",*args],input=src.encode(),env=env,
                                timeout=20,capture_output=True)
        text = (result.stdout+result.stderr).decode()
        self.assertEqual(result.returncode==0,ok,text)
        return text

    def test_check(self):
        for arg in ((),("check",),("--","check")):
            text = self.invoke(*arg)
            self.assertIn("600000",text)
            self.assertNotRegex(text,"PUT|DELETE|RELEASE")

    def test_apply(self):
        text = self.invoke("early")
        self.assertEqual(text.count("PUT 120000"),1)
        self.assertIn("Verified",text)
        self.assertNotRegex(text,"DELETE|RELEASE")

    def test_reject(self):
        for key,val in (("fault","literal"),("fault","lock"),("fault","read_error"),
                        ("enabled","false"),("sound","started"),("media","3"),("fw","1.75"),
                        ("init","120000"),("expect","120000"),("owned_by_us","yes")):
            text = self.invoke("early",ok=False,**{key:val})
            self.assertNotRegex(text,"PUT|DELETE")
        self.assertNotRegex(self.invoke("early","ignore",ok=False),"PUT|DELETE")

    def test_failure(self):
        self.assertIn("Rolled back",self.invoke("early",ok=False,fault="denied"))
        text = self.invoke("early",ok=False,fault="stale")
        self.assertEqual(text.count("DELETE"),1)
        self.assertIn("Rolled back",text)

    def test_restore(self):
        self.assertNotRegex(self.invoke("restore",ok=False,init="120000",expect="120000"),"DELETE")
        self.assertNotRegex(self.invoke("restore",ok=False,init="90000",owned_by_us="yes"),"DELETE")
        saved = dict(init="120000",expect="120000",owned_by_us="yes")
        text = self.invoke("restore",**saved)
        self.assertIn("DELETE",text)
        self.assertIn("RELEASE",text)
        self.assertNotIn("RELEASE",self.invoke("restore",ok=False,fault="nodelete",**saved))


if __name__ == "__main__":
    unittest.main()
