package org.m8tcommunity.smooth;

import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.provider.Settings;
import android.view.*;
import android.widget.*;
import java.text.DateFormat;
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
    private int page, position;
    private boolean zh, matched;
    private SharedPreferences notes;
    private LinearLayout body;
    private ScrollView scroll;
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
        String[] tabs={s("概览","Status"),s("调校","Tune"),s("复测","Verify")};
        for(int k=0;k<3;k++){
            final int i=k;
            button(nav,tabs[i],i==page,v->show(i,0)).setSelected(i==page);
        }
        scroll=new ScrollView(this);
        scroll.setSaveEnabled(false);
        root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        body=group(null,false); body.setPadding(0,0,0,d(18)); scroll.addView(body,-1,-2);
        if (!matched) {
            label(body,s("未匹配参考机型或固件 · 仅供查看",
                         "Unknown model or firmware · reference only"),15,GOLD,true);
        }
        if (page==0) overview(); else if(page==1) tune(); else verify();
        label(body,s("独立社区项目  /  1.0.0  ·  离线运行","Independent project  /  1.0.0  ·  Offline"),
            12,PALE,false).setGravity(Gravity.CENTER);
        setContentView(root);
        final ScrollView view=scroll;
        view.post(()->view.scrollTo(0,y));
    }
    private void overview() {
        LinearLayout info=card();
        label(info,matched?s("参考机型与版本匹配","Reference build matched"):
            s("参考版本  M8T / 1.76","Tested on M8T / 1.76"),13,matched?MINT:GOLD,true);
        title(info,Build.MODEL);
        para(info,"Android "+Build.VERSION.RELEASE+"   /   API "+Build.VERSION.SDK_INT+"   /   "+Build.DISPLAY);
        field(info,s("QQ 音乐标准版","QQ Music"),qq,WHITE);
        field(info,"Apple Music",apple,WHITE);
        if ("?".equals(qq)||"?".equals(apple)) para(info,s("? 表示未安装或版本不可读。","? means missing or unreadable."));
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
        button(panel,s("查看调校步骤","View tuning steps"),true,v->show(1,0));
        button(panel,s("重新读取","Refresh"),false,v->show(0,0));
    }
    private void tune() {
        LinearLayout task=card();
        title(task,s("01   保留 QQ 音乐任务","01   Keep the QQ task"));
        para(task,s("用标准版即可。短时切换时，先回 QQ 首页，再按系统 Home。避免划掉 QQ 卡片或清理全部，桌面可能强停应用，下次要重新加载。长时间闲置时留意耗电。",
            "Stay on the standard edition. For short breaks, return to the QQ home tab and press Home. Swiping the task away or clearing all can force a cold start. Keeping it alive may cost battery."));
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
        para(pc,s("开源包内的 check 读取组件和编译状态。apply 只关闭三项动画，restore 使用同机备份恢复。bench 可在电脑上测帧。助手不运行这些命令。",
            "The companion check reads widgets and ART status. apply disables only animations. restore uses the on-device backup. bench samples frames. These tools run separately."));
        para(pc,"github.com/Chihvane/M8T-Toolkit");
        button(pc,s("复制无标识摘要","Copy summary without IDs"),false,v->{
            read();
            String summary="M8T Toolkit 1.0.0\nReference build match = "+matched+
                "\nQQ Music = "+qq+"\nApple Music = "+apple+
                "\nWindow / Transition / Animator = "+String.join(" / ",current);
            ClipboardManager c=getSystemService(ClipboardManager.class);
            c.setPrimaryClip(ClipData.newPlainText("M8T",summary));
            toast(s("已复制版本和动画值","Versions and settings copied"));
        });
    }
}
