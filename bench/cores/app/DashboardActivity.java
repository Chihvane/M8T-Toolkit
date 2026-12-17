// SPDX-License-Identifier: MIT
package org.m8tcommunity.framebench;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.Locale;

/** The public launcher stays idle. Only an explicit tap starts our private test process. */
public final class DashboardActivity extends Activity {
    static final int BG=0xff0e1e2e, PANEL=0xff182e42, TEXT=0xfff5f8ff;
    static final int MUTED=0xffb7cfdf, GREEN=0xff83e4d0, WARM=0xffffcf93;
    static final String[] MODES={"ABDC","BCAD","CDBA","DACB"};
    final boolean zh=Locale.getDefault().getLanguage().equals("zh");
    final Handler timer=new Handler(Looper.getMainLooper());
    SharedPreferences prefs;
    Button action;
    LinearLayout page;
    TextView status;
    boolean waiting;
    String[] last;
    String message="";
    String t(String cn,String en){return zh?cn:en;}
    int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    GradientDrawable background(int color,int radius){
        GradientDrawable shape=new GradientDrawable();
        shape.setColor(color);
        shape.setCornerRadius(dp(radius));
        return shape;
    }
    TextView line(LinearLayout parent,String text,int size,int color,boolean bold,int gap){
        TextView v=new TextView(this);
        v.setText(text);
        v.setIncludeFontPadding(false);
        v.setTextSize(size);
        v.setTextColor(color);
        if(bold)v.setTypeface(Typeface.DEFAULT_BOLD);
        v.setLineSpacing(dp(2),1.04f);
        v.setPadding(0,dp(gap),0,dp(2));
        parent.addView(v);
        return v;
    }
    LinearLayout card(){
        LinearLayout p=new LinearLayout(this);
        p.setOrientation(LinearLayout.VERTICAL);
        p.setPadding(dp(16),dp(12),dp(16),dp(14));
        p.setBackground(background(PANEL,16));
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);
        lp.topMargin=dp(14);
        page.addView(p,lp);
        return p;
    }
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);
        prefs=getSharedPreferences("local",MODE_PRIVATE);
        if(b!=null){last=b.getStringArray("scores");waiting=b.getBoolean("running");}
        render();
    }
    @Override protected void onSaveInstanceState(Bundle b){
        super.onSaveInstanceState(b);
        b.putStringArray("scores",last);
        b.putBoolean("running",waiting);
    }
    long cooldown(){
        long prev=prefs.getLong("start",-1);
        long span=SystemClock.elapsedRealtime()-prev;
        return prev<0||span<0?0:Math.max(0,120000-span);
    }
    boolean supported(){
        return Build.VERSION.SDK_INT==33&&"Shanling M8T".equals(Build.MODEL)
            &&"Shanling_M8T".equals(Build.DEVICE)&&"1.76".equals(Build.DISPLAY);
    }
    boolean safeNow(){
        PowerManager power=getSystemService(PowerManager.class);
        return power.getCurrentThermalStatus()==PowerManager.THERMAL_STATUS_NONE
          && !power.isPowerSaveMode()&&!getSystemService(android.media.AudioManager.class).isMusicActive();
    }
    final Runnable check=new Runnable(){
        public void run(){
            if(waiting)return;
            long left=(cooldown()+999)/1000;
            String hint=!supported()?t("仅支持山灵 M8T V1.76 · Android 13","Requires M8T V1.76, Android 13"):
                left>0?t("请等设备冷却，最早还需 ","Cooldown · ")+left+" s":
                !safeNow()?t("请停播，等待设备冷却并确认省电模式已关闭","Stop playback, let the device cool and check power saver"):"";
            boolean ready=hint.isEmpty();
            action.setEnabled(ready);
            action.setAlpha(ready?1f:0.48f);
            status.setText(ready?message:hint);
            timer.postDelayed(this,1000);
        }
    };
    @Override protected void onResume(){
        super.onResume();
        timer.removeCallbacks(check);
        timer.post(check);
    }
    @Override protected void onPause(){timer.removeCallbacks(check);super.onPause();}
    void render(){
        ScrollView scroll=new ScrollView(this);
        scroll.setBackgroundColor(BG);
        page=new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(21),dp(23),dp(21),dp(30));
        scroll.addView(page);
        line(page,"M8T   /   FRAME LAB     0.2",13,GREEN,true,0);
        line(page,last==null?t("前台调度实测","Foreground CPU test"):t("本轮结果","Run results"),28,TEXT,true,10);
        if(last!=null){
            line(page,t("每组 48 帧。越过截止时间的帧越少越好。","48 frames per mode. Fewer missed deadlines are better."),14,MUTED,false,6);
            String[] title=zh?new String[]{"系统默认","工作线程避开核心 7","主线程限用大核","同时应用 B 和 C"}:
                new String[]{"Default","Workers avoid CPU 7","Main on big cores","Both B and C"};
            for(int j=0;j<4;j++){
                String[] r=last[j].split(" ");
                int count=Integer.parseInt(r[0]);
                LinearLayout c=card();
                line(c,(char)('A'+j)+"   "+title[j],15,TEXT,true,0);
                line(c,t("超时 ","Late ")+r[1]+" / "+count+"      P95  "+ms(r[2])+" ms",17,GREEN,true,7);
                line(c,t("计算中位 ","Work median ")+ms(r[4])+" ms    "+t("长间隔 ","Long gaps ")+r[3],13,MUTED,false,6);
            }
            line(page,t("P95 表示约 95% 匹配帧的耗时不超过这个数。长间隔按相邻回调超过 25 ms 统计。单轮结果会波动。计算变快不代表实际应用更流畅。","P95 covers 95% of matched frame durations. Long gaps count intervals above 25 ms between callbacks. Results vary. Faster calculations alone do not establish smoother apps."),13,MUTED,false,14);
        } else {
            line(page,t("用同一个模拟列表，对比四种线程安排。","Compare four CPU policies on the same synthetic list."),16,MUTED,false,6);
            LinearLayout c=card();
            line(c,t("A    系统默认","A    Default"),16,TEXT,true,0);
            line(c,t("B    工作线程避开核心 7","B    Workers avoid CPU 7"),16,TEXT,true,8);
            line(c,t("C    主线程限用大核","C    Main on big cores"),16,TEXT,true,8);
            line(c,t("D    同时应用 B 和 C","D    Both B and C"),16,TEXT,true,8);
        }
        line(page,t("仅测试本应用。不会加速或更改其他播放器、系统和固件。","Only this app is tested. Other apps, Android settings and firmware stay unchanged."),14,GREEN,true,16);
        line(page,t("约 12 秒，CPU 负载较高。请先停播、结束下载，等待设备冷却。按返回键可停止。","About 12 seconds at high CPU load. Stop playback and downloads and let the device cool. Back cancels."),14,MUTED,false,7);
        action=new Button(this);
        int i=prefs.getInt("block",0);
        action.setEnabled(false);
        action.setText(t("开始测试   ·   ","Start test   ·   ")+MODES[i]);
        action.setTextSize(16);action.setTypeface(Typeface.DEFAULT_BOLD);
        action.setTextColor(BG);action.setBackground(background(GREEN,14));
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);
        lp.topMargin=dp(14);action.setMinHeight(dp(51));
        page.addView(action,lp);
        status=line(page,"",13,WARM,false,8);
        line(page,t("无需联网。仅在本机保存轮次和冷却时间。Android 日志包含本程序的测试指标。","Offline. Stores only rotation and cooldown. Android logs include test metrics."),12,MUTED,false,8);
        action.setOnClickListener(v->{
            if(waiting||!supported()||cooldown()>0||!safeNow())return;
            waiting=true;action.setEnabled(false);
            prefs.edit().putLong("start",SystemClock.elapsedRealtime()).apply();
            startActivityForResult(new Intent(this,MainActivity.class).putExtra("block",i),10);
        });
        setContentView(scroll);
    }
    String ms(String x){return String.format(Locale.ROOT,"%.2f",Long.parseLong(x)/1000000.0);}
    @Override protected void onActivityResult(int req,int code,Intent data){
        super.onActivityResult(req,code,data);
        if(req!=10)return;
        waiting=false;
        last=code==RESULT_OK&&data!=null?data.getStringArrayExtra("result"):null;
        if(last!=null&&last.length==4){
            prefs.edit().putInt("block",(prefs.getInt("block",0)+1)%4).apply();
            message="";
        }else{
            last=null;
            message=t("本轮无效。请检查是否有播放、温度变化、切换应用或帧记录不完整。","Invalid run. Check focus, playback, heat or incomplete frames.");
            Toast.makeText(this,message,Toast.LENGTH_LONG).show();
        }
        render();
    }
}
