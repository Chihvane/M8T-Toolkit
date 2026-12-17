package org.m8tcommunity.smooth;

import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.*;
import android.provider.DocumentsContract;
import android.provider.Settings;
import android.view.*;
import android.widget.*;
import java.text.DateFormat;
import java.io.IOException;
import java.io.InputStream;
import java.util.*;

/** Offline, unprivileged companion. There is no shell or network client in this APK. */
public final class MainActivity extends Activity {
    private static final int BG = 0xff0e171b, CARD = 0xff19262b, PALE = 0xffc0ced1,
        WHITE = 0xfff4f8fa, MINT = 0xff79eac3, FOREST = 0xff19483f, GOLD = 0xffffce91;
    private static final String[] KEYS = { Settings.Global.WINDOW_ANIMATION_SCALE,
        Settings.Global.TRANSITION_ANIMATION_SCALE, Settings.Global.ANIMATOR_DURATION_SCALE };
    private static final String QQ = "com.tencent.qqmusic", APPLE = "com.apple.android.music";
    private final String[] current = new String[3];
    private String qq, apple;
    private String appVersion = "?";
    private int page, position;
    private boolean zh, matched;
    private SharedPreferences notes;
    private LinearLayout body;
    private ScrollView scroll;
    private static final int PICK_ZIP=176;
    private int result=Firmware.IDLE, percent;
    private Thread worker;
    private TextView progressLabel;
    private ProgressBar progressBar;
    private String s(String cn, String en) { return zh ? cn : en; }
    private int d(int x) { return Math.round(x * getResources().getDisplayMetrics().density); }
    private GradientDrawable box(int color, int radius) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color); g.setCornerRadius(d(radius)); return g;
    }
    private LinearLayout group(LinearLayout p, boolean horizontal) {
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(horizontal ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        if (horizontal) l.setGravity(Gravity.CENTER_VERTICAL);
        if (p != null) p.addView(l, -1, -2);
        return l;
    }
    private LinearLayout card() {
        LinearLayout c = group(body, false);
        c.setPadding(d(16),d(12),d(16),d(13)); c.setBackground(box(CARD,18));
        ((LinearLayout.LayoutParams)c.getLayoutParams()).topMargin = d(12);
        return c;
    }
    private TextView label(LinearLayout parent, String text, int size, int color, boolean bold) {
        TextView v = new TextView(this);
        v.setText(text); v.setTextSize(size); v.setTextColor(color); v.setLineSpacing(d(2),1);
        v.setPadding(0,d(4),0,d(4));
        if (bold) v.setTypeface(Typeface.DEFAULT,Typeface.BOLD);
        parent.addView(v,-1,-2);
        return v;
    }
    private void title(LinearLayout p, String t) { label(p,t,18,WHITE,true); }
    private void para(LinearLayout p, String t) { label(p,t,14,PALE,false); }
    private void field(LinearLayout p, String key, String value, int color) {
        LinearLayout r = group(p,true);
        label(r,key,14,PALE,false).setLayoutParams(new LinearLayout.LayoutParams(0,-2,1.2f));
        TextView tv = label(r,value,14,color,true);
        tv.setLayoutParams(new LinearLayout.LayoutParams(0,-2,1));
        tv.setGravity(Gravity.END);
    }
    private Button button(LinearLayout p,String caption,boolean filled,View.OnClickListener cb) {
        Button v = new Button(this);
        v.setText(caption); v.setAllCaps(false); v.setTextSize(14);
        v.setTextColor(filled ? BG : MINT);
        v.setBackground(new android.graphics.drawable.RippleDrawable(
            android.content.res.ColorStateList.valueOf(0x40ffffff),box(filled ? MINT : FOREST,12),null));
        v.setMinWidth(0); v.setMinimumWidth(0); v.setMinHeight(d(48)); v.setMinimumHeight(d(48));
        v.setPadding(d(6),d(6),d(6),d(6));
        v.setOnClickListener(cb);
        boolean row = p.getOrientation()==LinearLayout.HORIZONTAL;
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(row?0:-1,-2,row?1:0);
        if (!row) lp.topMargin=d(9); else lp.setMarginStart(d(4));
        p.addView(v,lp); return v;
    }
    private String installed(String pkg) {
        try { return Checks.version(getPackageManager().getPackageInfo(pkg,0).versionName); }
        catch (PackageManager.NameNotFoundException | SecurityException e) { return "?"; }
    }
    private void read() {
        matched = Checks.matches(Build.MODEL, Build.DEVICE, Build.VERSION.SDK_INT, Build.DISPLAY);
        qq=installed(QQ); apple=installed(APPLE);
        for(int i=0;i<3;i++) {
            try { current[i]=Checks.scale(Settings.Global.getString(getContentResolver(),KEYS[i])); }
            catch (SecurityException e) { current[i]="?"; }
        }
    }
    private String formatScale(String val) {
        return val.equals("0") ? s("已关闭","Off") : val.equals("?") ? s("未知","Unknown") : val+"×";
    }
    private void toast(String text) { Toast.makeText(this,text,Toast.LENGTH_LONG).show(); }
    private void jump(String action) {
        try {
            Intent i = new Intent(action);
            if (Intent.ACTION_MAIN.equals(action)) i.addCategory(Intent.CATEGORY_HOME);
            else i.setPackage("com.android.settings");
            startActivity(i);
        } catch (ActivityNotFoundException | SecurityException e) {
            toast(s("系统未提供此入口，请手动打开。","Open this screen manually."));
        }
    }
    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        try {
            String name = getPackageManager().getPackageInfo(getPackageName(),0).versionName;
            if (name != null && !name.isEmpty()) appVersion = name;
        } catch (PackageManager.NameNotFoundException | SecurityException ignored) {}
        notes = getSharedPreferences("local",MODE_PRIVATE);
        zh = notes.getBoolean("zh", Locale.getDefault().getLanguage().equals("zh"));
        if (b != null) { page=b.getInt("page"); position=b.getInt("y"); }
    }
    @Override public void onSaveInstanceState(Bundle b) {
        b.putInt("page",page); b.putInt("y",scroll==null?0:scroll.getScrollY());
        super.onSaveInstanceState(b);
    }
    @Override protected void onPause() {
        position=scroll==null?0:scroll.getScrollY();
        super.onPause();
    }
    @Override protected void onResume() { super.onResume(); show(page,position); }
    @Override protected void onDestroy() {
        cancelCheck();
        super.onDestroy();
    }
    private void show(int target,int y) {
        page=target; read();
        LinearLayout root=group(null,false);
        root.setBackgroundColor(BG); root.setPadding(d(15),d(12),d(15),0);
        LinearLayout top=group(root,true);
        ImageView mark=new ImageView(this); mark.setImageResource(R.drawable.wave);
        top.addView(mark,d(38),d(38));
        TextView heading=label(top,s("  M8T 流畅助手","  M8T Toolkit"),18,WHITE,true);
        heading.setLayoutParams(new LinearLayout.LayoutParams(0,-2,1));
        button(top,s("EN","中文"),false,v->{
            zh=!zh; notes.edit().putBoolean("zh",zh).apply(); show(page,0);
        }).setLayoutParams(new LinearLayout.LayoutParams(d(57),-2));
        LinearLayout nav=group(root,true);
        nav.setPadding(0,d(10),0,d(3));
        String[] tabs={s("概览","Status"),s("固件","Update"),s("调校","Tune"),s("复测","Verify")};
        for(int k=0;k<tabs.length;k++){
            final int i=k;
            button(nav,tabs[i],i==page,v->show(i,0)).setSelected(i==page);
        }
        scroll=new ScrollView(this);
        scroll.setSaveEnabled(false);
        root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        body=group(null,false); body.setPadding(0,0,0,d(18)); scroll.addView(body,-1,-2);
        if (!matched && page!=1) {
            label(body,s("未匹配参考机型或固件 · 仅供查看",
                         "Unknown model or firmware · reference only"),15,GOLD,true);
        }
        progressLabel=null; progressBar=null;
        if (page==0) overview(); else if(page==1) firmware(); else if(page==2) tune(); else verify();
        label(body,s("独立社区项目","Independent project")+"  /  "+appVersion+"  ·  "+s("离线运行","Offline"),
            12,PALE,false).setGravity(Gravity.CENTER);
        setContentView(root);
        final ScrollView view=scroll;
        view.post(()->view.scrollTo(0,y));
    }
    private void cacheRecovery() {
        String steps=s(
            "仅限用旧版电脑工具执行过 cache-early 的原机。更新或卸载助手不会恢复系统设置。\n\n"+
            "在新版工具包目录打开 Windows 命令提示符（cmd），依次运行以下命令。\n\n"+
            "1. Run-M8T.cmd cache-check\n"+
            "仅当工具确认原机恢复标记和当前 120000 ms 覆盖值均匹配时继续。若不匹配或无法确认，请停止。\n\n"+
            "2. Run-M8T.cmd cache-restore\n\n"+
            "3. Run-M8T.cmd cache-check\n"+
            "确认已恢复原厂 600000 ms（10 分钟），且恢复标记已移除。",
            "Only for the original player where you used cache-early. Updating or uninstalling this APK leaves system settings unchanged.\n\n"+
            "Open Windows Command Prompt (cmd) in the new toolkit folder and run these commands.\n\n"+
            "1. Run-M8T.cmd cache-check\n"+
            "Continue only if the tool confirms both the original device marker and the 120000 ms override. Stop on any mismatch or uncertainty.\n\n"+
            "2. Run-M8T.cmd cache-restore\n\n"+
            "3. Run-M8T.cmd cache-check\n"+
            "Confirm the stock 600000 ms (10 minutes) and removal of the marker.");
        new AlertDialog.Builder(this).setTitle(s("用电脑恢复冻结等待","Restore the freeze delay on a PC"))
            .setMessage(steps).setPositiveButton(android.R.string.ok,null).show();
    }
    private void overview() {
        LinearLayout notice=card();
        label(notice,s("已撤回 2 分钟冻结选项","2-minute freeze option retired"),16,GOLD,true);
        para(notice,s("实测中，系统曾在冻结期间终止 QQ 音乐播放进程。若用过旧版 cache-early，请用电脑检查并恢复。",
            "Android terminated a frozen QQ Music playback process during testing. If you used cache-early, check and restore it on a PC."));
        button(notice,s("查看电脑恢复步骤","View PC recovery steps"),false,v->cacheRecovery());
        LinearLayout info=card();
        label(info,matched?s("参考机型与版本匹配","Reference build matched"):
            s("参考版本  M8T / 1.76","Tested on M8T / 1.76"),13,matched?MINT:GOLD,true);
        title(info,Build.MODEL);
        para(info,"Android "+Build.VERSION.RELEASE+"   /   API "+Build.VERSION.SDK_INT+"   /   "+Build.DISPLAY);
        field(info,s("QQ 音乐标准版","QQ Music"),qq,WHITE);
        field(info,"Apple Music",apple,WHITE);
        if ("?".equals(qq)||"?".equals(apple)) para(info,s("? 表示未安装或版本不可读。","? means missing or unreadable."));
        button(info,s("查看系统与常用应用","System and apps"),false,v->systemReport());
        LinearLayout panel=card();
        title(panel,s("动画缩放","Animation scales"));
        label(panel,Checks.disabled(current)+s(" / 3 项已确认关闭"," / 3 confirmed off"),14,MINT,true);
        String[] names={s("窗口动画","Window"),s("过渡动画","Transition"),s("动画程序时长","Animator duration")};
        for (int i=0;i<3;i++) field(panel,names[i],formatScale(current[i]),current[i].equals("0")?MINT:WHITE);
        String saved=notes.getString("initial",null);
        if (saved!=null) {
            String stamp=DateFormat.getDateTimeInstance(DateFormat.SHORT,DateFormat.SHORT)
                .format(new Date(notes.getLong("when",0)));
            para(panel,s("已记下的原值（按上表顺序）","Recorded values in the order above")+"\n"+saved+"  ·  "+stamp);
            button(panel,s("清除本机笔记","Forget note"),false,v->
                new AlertDialog.Builder(this).setMessage(s("删除这份原值记录？系统设置保持不变。",
                    "Forget the recorded scales? System settings stay as they are."))
                .setNegativeButton(android.R.string.cancel,null)
                .setPositiveButton(android.R.string.ok,(a,b)->{
                    notes.edit().remove("initial").remove("when").apply(); show(0,0);
                }).show());
        } else if (matched && Checks.canNote(current)) {
            button(panel,s("记下三项原值","Record these values"),false,v->{
                read();
                if (matched && Checks.canNote(current) && !notes.contains("initial")) {
                    notes.edit().putString("initial",String.join("  /  ",current))
                        .putLong("when",System.currentTimeMillis()).apply();
                }
                show(0,0);
            });
        }
        para(panel,s("笔记只存在助手内，卸载即丢失。返回此页会重新读取系统值。",
            "Notes are local and lost on uninstall. Returning refreshes the readings."));
        button(panel,s("查看调校步骤","View tuning steps"),true,v->show(2,0));
        button(panel,s("重新读取","Refresh"),false,v->show(0,0));
    }
    private void systemReport() {
        ScrollView list=new ScrollView(this);
        LinearLayout p=group(null,false);
        p.setPadding(d(22),d(10),d(22),d(12));
        list.addView(p,-1,-2);
        ActivityManager.MemoryInfo mem=new ActivityManager.MemoryInfo();
        try {
            getSystemService(ActivityManager.class).getMemoryInfo(mem);
            field(p,s("可用 / 总内存","Free / total RAM"),
                String.format(Locale.ROOT,"%.1f / %.1f GiB",mem.availMem/1073741824.0,mem.totalMem/1073741824.0),
                mem.lowMemory?GOLD:MINT);
            if (mem.lowMemory) para(p,s("系统报告内存紧张。先完成正在进行的任务再测试。","Android reports low memory. Finish active tasks before testing."));
        } catch (RuntimeException e) { para(p,s("无法读取内存状态","Memory reading unavailable")); }
        try {
            PowerManager power=getSystemService(PowerManager.class);
            int level=power.getCurrentThermalStatus();
            String[] labels=zh?new String[]{"正常","轻微","中等","严重","临界","紧急","即将关机"}:
                new String[]{"None","Light","Moderate","Severe","Critical","Emergency","Shutdown"};
            field(p,s("温控等级","Thermal status"),
                level>=0 && level<labels.length?labels[level]+" · "+level:"?",level==0?MINT:GOLD);
            boolean saving=power.isPowerSaveMode();
            field(p,s("省电模式","Battery saver"),saving?s("开启","On"):s("关闭","Off"),saving?GOLD:WHITE);
            if (level>=2) para(p,s("暂停性能测试，等温控恢复后再比较。","Pause testing until the device cools down."));
        } catch (RuntimeException e) { para(p,s("无法读取电源状态","Power status unavailable")); }
        try {
            String finish=Settings.Global.getString(getContentResolver(),"always_finish_activities");
            if ("1".equals(finish)) label(p,s("开发者选项已开启「不保留活动」，离开页面可能触发重建。",
                "Don't keep activities is on. Leaving a screen may force recreation."),14,GOLD,true);
        } catch (SecurityException ignored) {}
        title(p,s("音乐与流媒体","Music and streaming"));
        String[][] rows={
            {s("山灵音乐","Shanling Music"),"com.shanling.MusicApp"},
            {"Apple Music",APPLE},{"Apple Classical","com.apple.android.music.classical"},
            {"TIDAL","com.aspiro.tidal"},{"Spotify","com.spotify.music"},
            {s("酷狗蝰蛇","Viper HiFi"),"com.kugou.viper"},
            {s("QQ 音乐","QQ Music"),QQ},{s("QQ 音乐简洁版","QQ Music Lite"),"com.tencent.freemusic"},
            {"Chrome","com.android.chrome"},{"WebView","com.google.android.webview"},
            {s("系统设置","Settings"),"com.android.settings"},{"Launcher3","com.android.launcher3"},
            {"System UI","com.android.systemui"},{"DocumentsUI","com.android.documentsui"}
        };
        for (int i=0;i<rows.length;i++) {
            if (i==8) title(p,s("常用组件","System components"));
            String version=installed(rows[i][1]);
            field(p,rows[i][0],version,"?".equals(version)?PALE:WHITE);
        }
        para(p,s("仅列版本，? 表示未安装或不可读。此页每次打开时读取一次。查看 ART 编译状态与历史慢帧需电脑工具。",
            "Versions only. ? means absent or unreadable. Reopen for a new snapshot. ART and historical frames require the PC tools."));
        new AlertDialog.Builder(this).setTitle(s("系统与应用","System and apps")).setView(list)
            .setPositiveButton(android.R.string.ok,null).show();
    }
    private void firmware() {
        Firmware.Device device=Firmware.device(Build.MODEL,Build.DEVICE,Build.VERSION.SDK_INT,Build.DISPLAY);
        LinearLayout info=card();
        label(info,s("原厂参考版本   /   V1.76","Stock reference   /   V1.76"),13,MINT,true);
        title(info,Build.MODEL+"   ·   "+Build.DISPLAY);
        if (device==Firmware.Device.SAME)
            para(info,s("已是参考版本，跳过刷写。可直接查看调校步骤。","Reference version installed. Skip flashing and go to Tune."));
        else if (device==Firmware.Device.NEWER)
            para(info,s("本机版本更新，请勿降级至 1.76。","Newer build detected. Do not downgrade to 1.76."));
        else if (device==Firmware.Device.OLDER)
            para(info,s("显示版本低于 1.76，先在山灵官网或技术支持中核对可用更新。","Older build shown. Check Shanling or Support for eligible updates."));
        else label(info,s("机型或版本未确认，勿据此安装。","Unverified device or build. Do not install based on this check."),14,GOLD,true);
        int charge=-1;
        long free=-1;
        try {
            charge=getSystemService(BatteryManager.class).getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY);
            free=new StatFs(Environment.getDataDirectory().getAbsolutePath()).getAvailableBytes();
        } catch(RuntimeException ignored) {}
        field(info,s("电池","Battery"),charge>=0 && charge<=100 ? charge+"%" : "?",charge==100?MINT:GOLD);
        field(info,s("内部可用空间","Internal free"),free>=0 ? String.format(Locale.ROOT,"%.1f GB",free/1e9):"?",
            free>=5000000000L?MINT:GOLD);
        LinearLayout box=card();
        title(box,s("离线核对官方 ZIP","Check local firmware ZIP"));
        para(box,s("只读所选本地文件，对比国际站 1.76 样本的大小和 SHA-256。不会解压、安装或重启。",
            "Compares one local file with the international 1.76 sample by size and SHA-256. No extraction, install or restart."));
        if (result==Firmware.RUNNING) {
            progressBar=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
            progressBar.setMax(100);
            box.addView(progressBar,-1,d(12));
            progressLabel=label(box,"",14,MINT,true);
            displayProgress(percent);
            button(box,s("取消校验","Cancel check"),false,v->{cancelCheck();show(1,0);});
        } else {
            String msg="";
            switch(result) {
                case Firmware.MATCH:
                    msg=s("大小和 SHA-256 均与样本一致","Size and SHA-256 match the sample"); break;
                case Firmware.WRONG_SIZE:
                    msg=s("大小不符，请勿使用此文件升级。","Unexpected size. Do not install this file."); break;
                case Firmware.WRONG_HASH:
                    msg=s("SHA-256 不符，请勿使用此文件升级。","SHA-256 mismatch. Do not install this file."); break;
                case Firmware.CANCELLED:
                    msg=s("已取消。未完成校验。","Cancelled. File not verified."); break;
                case Firmware.ERROR:
                    msg=s("无法读取本地文件，请重新选择或在电脑核验。","Could not read the file. Retry or check it on a computer."); break;
            }
            if (!msg.isEmpty()) label(box,msg,15,result==Firmware.MATCH?MINT:GOLD,true);
            if (result==Firmware.MATCH) {
                label(box,"1,269,452,465 B\n"+Firmware.SHA256,12,PALE,false).setTextIsSelectable(true);
                para(box,s("仅代表刚选的文件内容匹配。此摘要由项目计算，机型和升级资格仍需另行确认。",
                    "Applies only to the file just read. This project computed the hash. Device eligibility is separate."));
            }
            button(box,s("选择本地固件 ZIP","Choose local ZIP"),true,v->chooseZip());
        }
        LinearLayout official=card();
        title(official,s("山灵官方下载页","Shanling downloads"));
        para(official,s("通过外部浏览器访问。工具包 ZIP 不可刷入。","Opens an external browser. Never flash the toolkit ZIP."));
        button(official,s("中国站  ·  M8T","China  ·  M8T"),false,v->official(false));
        button(official,s("国际站  ·  M8T","International  ·  M8T"),false,v->official(true));
        LinearLayout steps=card();
        title(steps,s("升级前核对","Before an update"));
        para(steps,s("仅在原厂确认可升级时操作。先备份数据、恢复脚本调整过的动画并充满电。若用过 cache-early，请先按概览里的电脑步骤恢复冻结等待。复制后仍须留足 5 GB 空间。",
            "Check update eligibility, back up data, restore animation changes and fully charge. If you used cache-early, first follow the PC recovery steps in Status. Keep at least 5 GB free after copying."));
        if (device==Firmware.Device.OLDER && result!=Firmware.WRONG_HASH && result!=Firmware.WRONG_SIZE && result!=Firmware.ERROR) {
            para(steps,s("在线更新可进「技术支持 → 固件升级 → 在线升级」。本地更新只用山灵原包，整包不解压放到机身存储根目录，核对后在「本地升级」里选它。按系统提示完成，勿中断。",
                "Use Support → Update → Online Update. For local update, copy the original ZIP intact to the internal storage root. Verify it, choose Local Update, and follow device prompts without interruption."));
        } else {
            para(steps,s("已装 1.76 或更高版本请跳过。不确定时在「技术支持」中查看原厂信息，勿强制安装。",
                "Skip if on 1.76 or later. If unsure, check Support. Do not force installation."));
        }
        if(matched) button(steps,s("前往调校","Go to Tune"),false,v->show(2,0));
    }
    private void official(boolean international) {
        Uri uri=Uri.parse(international?"https://en.shanling.com/download/123":"https://shanling.com/download/145");
        try { startActivity(new Intent(Intent.ACTION_VIEW,uri).addCategory(Intent.CATEGORY_BROWSABLE)); }
        catch (ActivityNotFoundException | SecurityException e) {
            new AlertDialog.Builder(this).setMessage(uri.toString()).setPositiveButton(android.R.string.ok,null).show();
        }
    }
    private void chooseZip() {
        result=Firmware.IDLE;
        Intent pick=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType("*/*").putExtra(Intent.EXTRA_LOCAL_ONLY,true)
            .putExtra(DocumentsContract.EXTRA_INITIAL_URI,DocumentsContract.buildDocumentUri(
                "com.android.externalstorage.documents","primary:Download"));
        try { startActivityForResult(pick,PICK_ZIP); }
        catch (ActivityNotFoundException | SecurityException e) {
            result=Firmware.ERROR; show(1,0);
        }
    }
    private void cancelCheck() {
        if (worker!=null) { worker.interrupt(); worker=null; }
        result=Firmware.CANCELLED;
    }
    private void displayProgress(int value) {
        percent=value;
        if (progressBar!=null) progressBar.setProgress(value);
        if (progressLabel!=null) progressLabel.setText(s("正在校验  ","Checking  ")+value+"%");
    }
    @Override protected void onActivityResult(int req,int code,Intent data) {
        super.onActivityResult(req,code,data);
        if (req!=PICK_ZIP) return;
        cancelCheck();
        position=0;
        if (code!=RESULT_OK) return;
        final Uri uri=data==null?null:data.getData();
        if (uri==null || !"content".equals(uri.getScheme())) { result=Firmware.ERROR; return; }
        result=Firmware.RUNNING;
        percent=0;
        worker=new Thread(()->{
            final Thread task=Thread.currentThread();
            int state;
            try {
                ParcelFileDescriptor file=getContentResolver().openFileDescriptor(uri,"r");
                if (file==null) throw new IOException("No file");
                try (InputStream stream=new ParcelFileDescriptor.AutoCloseInputStream(file)) {
                    state=Firmware.compare(stream,file.getStatSize(),value->{
                        runOnUiThread(()->{ if (worker==task) displayProgress(value); });
                        return !task.isInterrupted();
                    });
                }
            } catch (IOException | RuntimeException e) { state=Firmware.ERROR; }
            final int verdict=state;
            runOnUiThread(()->{
                if (worker!=task || isDestroyed() || isFinishing()) return;
                worker=null;
                result=verdict;
                if (page==1) show(1,0);
            });
        },"LocalFirmwareCheck");
        worker.start();
    }
    private void tune() {
        LinearLayout common=card();
        title(common,s("先检查全机状态","Start with the system"));
        para(common,s("多个应用一起变慢时，先核对温控、省电与可用内存。暂停批量安装或媒体扫描后，在相同页面重试。避免频繁清后台。","For simultaneous slowdowns check thermal state, power saver and memory. Compare again after bulk installs or scans finish. Avoid repeated task clearing."));
        button(common,s("查看系统与常用应用","System and apps"),false,v->systemReport());
        LinearLayout task=card();
        title(task,s("01   保留 QQ 音乐任务","01   Keep the QQ task"));
        para(task,s("使用标准版时，短时切换可先回 QQ 首页，再按系统 Home。划掉卡片或清理全部可能触发冷启动。保留卡片也无法保证播放进程持续运行。长时间闲置时留意耗电。",
            "In the standard edition, return to the QQ home tab and press Home for short breaks. Clearing tasks may force a cold start. Keeping the task cannot guarantee the playback process stays alive. Watch for idle battery drain."));
        LinearLayout widget=card();
        title(widget,s("02   检查桌面小组件","02   Check home widgets"));
        para(widget,s("手动检查所有桌面页。如果有 Apple Music「最近播放」大列表（通常 4×3），可长按外缘拖到「移除」。保留 4×1 播放控件，避开「卸载」。没有列表就跳过。",
            "Check every home page manually. If Apple Music Recently Played is present (usually 4×3), drag its edge to Remove. Keep the 4×1 controls. Avoid Uninstall. Skip if absent."));
        para(widget,s("若要恢复，长按桌面空白处，在小组件里重新添加。空页可能消失，位置可能改变。",
            "To restore, long-press a blank area and add the widget again. Empty pages and placement may change."));
        if(matched) button(widget,s("前往桌面检查","Go to Home"),false,v->jump(Intent.ACTION_MAIN));
        LinearLayout anim=card();
        title(anim,s("03   缩短切换动画","03   Shorten transitions"));
        para(anim,s("先在概览记下三项原值。在已启用的开发者选项里，将窗口动画、过渡动画、动画程序时长缩放分别设为关闭。影响全系统。若不习惯，请按记录逐项改回。",
            "First record your values in Status. In Developer options, if already enabled, set Window, Transition and Animator duration scales to Off. This affects all apps. Restore each original scale to undo."));
        para(anim,s("助手不会写设置。无需为此开启 USB 调试。","The app cannot write settings. USB debugging is unnecessary for these steps."));
        if(matched) button(anim,s("打开开发者选项","Open Developer options"),true,
            v->jump(Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS));
        button(anim,s("返回概览核对","Check status"),false,v->show(0,0));
    }
    private void verify() {
        LinearLayout compare=card();
        title(compare,s("每次只改一项","Change one thing at a time"));
        para(compare,s("分别在调整前后从系统设置按 Home 三次。保持同一桌面页、播放与联网状态。再短时切回 QQ 首页，分别判断回桌面和应用内卡顿。",
            "Before and after each change, press Home from Settings three times. Keep the same desktop page, playback and network state. Check QQ resume separately."));
        if(matched) button(compare,s("打开系统设置","Open Settings"),true,v->jump(Settings.ACTION_SETTINGS));
        LinearLayout results=card();
        label(results,s("单台 M8T 1.76  ·  历史对照","One M8T 1.76  ·  Reference data"),13,MINT,true);
        label(results,"154.4 → 41.1 ms",24,WHITE,true);
        para(results,s("移除 4×3 最近播放前后，回桌面 700 毫秒内最慢帧的中位数，各三次。仅描述这次对照，无法推算整机提速。",
            "Median worst frame within 700 ms of returning Home, three runs each before and after removing Recently Played. Results are specific to this test."));
        LinearLayout pc=card();
        title(pc,s("可选的电脑工具","Optional PC tools"));
        para(pc,s("check 读取组件和编译状态。apply 关闭三项动画，restore 只用同机备份恢复动画。bench 可测帧。助手不运行这些电脑命令。",
            "check reads widgets and ART status. apply disables animations. restore only restores animation scales from the on-device backup. bench samples frames. The app runs none of these PC commands."));
        button(pc,s("旧版冻结策略恢复步骤","Legacy freeze recovery"),false,v->cacheRecovery());
        para(pc,"github.com/Chihvane/M8T-Toolkit");
        button(pc,s("复制无标识摘要","Copy summary without IDs"),false,v->{
            read();
            String summary="M8T Toolkit "+appVersion+"\nReference build match = "+matched+
                "\nQQ Music = "+qq+"\nApple Music = "+apple+
                "\nWindow / Transition / Animator = "+String.join(" / ",current);
            ClipboardManager c=getSystemService(ClipboardManager.class);
            c.setPrimaryClip(ClipData.newPlainText("M8T",summary));
            toast(s("已复制版本和动画值","Versions and settings copied"));
        });
    }
}
