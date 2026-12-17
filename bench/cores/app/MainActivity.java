// SPDX-License-Identifier: MIT
package org.m8tcommunity.framebench;

import android.app.Activity;
import android.content.Intent;
import java.util.Locale;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.os.Bundle;
import android.os.Debug;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Looper;
import android.os.PowerManager;
import android.os.Process;
import android.util.Log;
import android.view.Choreographer;
import android.view.FrameMetrics;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import java.io.*;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;


/** Synthetic foreground list, no music or permissions. All controls target this process. */
public final class MainActivity extends Activity implements Choreographer.FrameCallback {
    static final String TAG="FrameLabM8T";
    static final int N=48, WARM=10, WORKERS=4;
    static final String PLAN="ABDCBCADCDBADACB";
    String ORDER="ABDC";
    static long ns(){return System.nanoTime();}
    static void require(boolean ok,String why){if(!ok)throw new IllegalStateException(why);}
    static void log(String text){Log.i(TAG,text);}
    final String[] result=new String[4];
    final boolean zh=Locale.getDefault().getLanguage().equals("zh");
    final PowerManager.OnThermalStatusChangedListener monitor=status->{if(status>0)hot=true;};
    static long q(long[] arr,int n,int p){
        if(n<=0)return -1;
        long[] z=Arrays.copyOf(arr,n);
        Arrays.sort(z);
        return z[(n*p+99)/100-1];
    }
    static String read(String path)throws Exception {
        StringBuilder b=new StringBuilder();
        try(BufferedReader r=new BufferedReader(new FileReader(path))){
            for(String s;(s=r.readLine())!=null;)b.append(s).append('\n');
        }
        return b.toString().trim();
    }
    static String cpus(int tid)throws Exception {
        for(String s:read("/proc/self/task/"+tid+"/status").split("\n"))
            if(s.startsWith("Cpus_allowed_list:"))return s.split(":")[1].trim();
        throw new IOException();
    }
    static String group(int tid)throws Exception {
        return read("/proc/self/task/"+tid+"/cpuset").replace('/','_');
    }
    // These are the two possible policies for our own main thread on the 8-core reference device.
    static boolean mask(String hex)throws Exception {
        require(hex.equals("f0")||hex.equals("ff"),"mask");
        int target=Process.myPid();
        java.lang.Process proc=new ProcessBuilder("/system/bin/taskset","-p",hex,
                Integer.toString(target)).redirectErrorStream(true).start();
        try {
            if(!proc.waitFor(1,TimeUnit.SECONDS)){proc.destroyForcibly();return false;}
            return proc.exitValue()==0 && cpus(target).equals(hex.equals("f0")?"4-7":"0-7");
        } finally {proc.getInputStream().close();proc.getErrorStream().close();proc.getOutputStream().close();}
    }
    static long[] stats(int tid)throws Exception {
        String p="/proc/self/task/"+tid+"/";
        long[] a=new long[4];
        String[] s=read(p+"schedstat").split("\\s+");
        a[0]=Long.parseLong(s[0]);a[1]=Long.parseLong(s[1]);
        int i=0;
        for(String row:read(p+"time_in_state").split("\n")){
            if(row.equals("cpu0"))i=2;
            else if(row.equals("cpu4"))i=3;
            else if(i>0)a[i]+=Long.parseLong(row.split("\\s+")[1]);
        }
        return a;
    }
    static int mix(int seed,int count){
        int x=seed;
        for(int i=0;i<count;i++){
            x^=x<<13; x^=x>>>17;x^=x<<5;
        }
        return x;
    }
    final Handler ui=new Handler(Looper.getMainLooper());
    HandlerThread collector;
    PowerManager power;
    volatile boolean hot;
    Panel view;
    volatile boolean alive;
    final Object affinityLock=new Object();
    boolean changed; // Guard all changes, including cancellation, with affinityLock.
    Window.OnFrameMetricsAvailableListener listener;
    void selectBig()throws Exception {
        synchronized(affinityLock){
            require(alive,"interrupted");
            changed=true;
            require(mask("f0"),"affinity");
        }
    }
    void restore()throws Exception {
        synchronized(affinityLock){
            if(!changed)return;
            require(mask("ff"),"restore");
            changed=false;
        }
    }
    volatile int guardValue;
    volatile int phase=-1;
    volatile String caption=zh?"准备测量":"Preparing";
    long[] costs=new long[40];
    int warmIndex,work=300000;
    static final class Record {
        final long[] vs=new long[N], busy=new long[N], physical=new long[N], at=new long[N];
        final long[] ft=new long[300], total=new long[300], deadline=new long[300];
        int received,loss,count=-WARM;
        final String[] workerCpuset=new String[WORKERS];
        final int[] nice=new int[WORKERS];
        final long[] jobs=new long[WORKERS];
        final CountDownLatch ready=new CountDownLatch(WORKERS);
        final CountDownLatch done=new CountDownLatch(WORKERS);
        volatile boolean run,stop;
        volatile long limit;
        long[] before;
        String mainGroup,mainCpus;
        int mainNice;
        long elapsed;
        final int id;
        final char mode;
        Record(int i,char m){id=i;mode=m;}
    }
    volatile Record active;
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        if(b!=null){finish();return;}
        int block=getIntent().getIntExtra("block",0);
        if(block<0||block>3){finish();return;}
        ORDER=PLAN.substring(4*block,4*block+4);
        log("block "+block);
        power=getSystemService(PowerManager.class);
        power.addThermalStatusListener(monitor);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().setStatusBarColor(0xff102336);
        getWindow().setNavigationBarColor(0xff102336);
        collector=new HandlerThread("frame-metrics");
        collector.start();
        listener=(window,f,drop)->{
            Record r=active;
            if(r==null)return;
            synchronized(r){
                int k=r.received;
                if(k>=r.ft.length){r.loss++;return;}
                r.loss+=drop;
                r.ft[k]=f.getMetric(FrameMetrics.VSYNC_TIMESTAMP);
                r.total[k]=f.getMetric(FrameMetrics.TOTAL_DURATION);
                r.deadline[k]=f.getMetric(FrameMetrics.DEADLINE);
                r.received++;
            }
        };
        getWindow().addOnFrameMetricsAvailableListener(listener,new Handler(collector.getLooper()));
        view=new Panel();
        setContentView(view);
        alive=true;
        ui.postDelayed(()->{
            if(!alive)return;
            if(!hasWindowFocus()||!android.os.Build.MODEL.equals("Shanling M8T")
                    || !android.os.Build.DEVICE.equals("Shanling_M8T")||android.os.Build.VERSION.SDK_INT!=33){
                abort("device");return;
            }
            Choreographer.getInstance().postFrameCallback(this);
        },1400);
        ui.postDelayed(()->{if(alive)abort("timeout");},38000);
    }
    synchronized void abort(String kind){
        if(!alive)return;
        alive=false;log("abort "+kind);
        Record r=active;
        if(r!=null)r.stop=true;
        new Thread(()->{
            try{
                restore();
                log("restored cancel");
            }catch(Exception failed){
                // Only the manifest-private :bench process. Never leave it cached with our mask.
                log("abort restore_failed");
                if(getPackageName().concat(":bench").equals(android.app.Application.getProcessName()))
                    Process.killProcess(Process.myPid());
            }
            ui.post(()->{if(!isFinishing())finish();});
        },"restore").start();
    }
    @Override public void onPause(){
        abort("paused");
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        super.onPause();
    }
    @Override protected void onDestroy(){
        ui.removeCallbacksAndMessages(null);
        if(power!=null)power.removeThermalStatusListener(monitor);
        if(listener!=null)getWindow().removeOnFrameMetricsAvailableListener(listener);
        if(collector!=null)collector.quitSafely();
        super.onDestroy();
    }
    void background(Record r,int i,boolean reserve){
        new Thread(()->{
            try{
                Process.setThreadPriority(0);
                int tid=Process.myTid();
                if(reserve){
                    java.lang.Process job=new ProcessBuilder("/system/bin/taskset","-p","7f",
                        Integer.toString(tid)).redirectErrorStream(true).start();
                    try {
                        if(!job.waitFor(1200,TimeUnit.MILLISECONDS)){job.destroyForcibly();throw new IOException();}
                        require(job.exitValue()==0&&"0-6".equals(cpus(tid)),"worker_mask");
                    }finally{job.getInputStream().close();job.getErrorStream().close();job.getOutputStream().close();}
                }
                r.workerCpuset[i]=group(tid)+"@"+cpus(tid);
                r.nice[i]=Process.getThreadPriority(tid);
                r.ready.countDown();
                while(!r.run&&!r.stop&&alive)Thread.sleep(1);
                long total=0;
                int x=257+i;
                while(alive&&!r.stop&&ns()<r.limit){
                    x=mix(x,65536); total++;
                }
                r.jobs[i]=total;
                guardValue=x;
            } catch(Exception e){abort("worker_"+e.getClass().getSimpleName());}
            finally{r.done.countDown();}
        },"catalog-"+i).start();
    }
    void next(int i){
        if(!alive)return;
        if(hot || !hasWindowFocus() || power.getCurrentThermalStatus()!=PowerManager.THERMAL_STATUS_NONE
                || power.isPowerSaveMode() || getSystemService(android.media.AudioManager.class).isMusicActive()){
            abort("guard");return;
        }
        if(i==ORDER.length()){
            alive=false;log("end "+i+" "+work);
            setResult(RESULT_OK,new Intent().putExtra("result",result));
            finish();
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);view.invalidate();return;
        }
        phase=i;
        char m=ORDER.charAt(i);
        caption=(zh?"第 ":"Test ")+(i+1)+" / "+ORDER.length()+(zh?" 组":"");
        view.invalidate();
        new Thread(()->{
            try{
                if(!alive)return;
                int tid=Process.myPid();
                require("0-7".equals(cpus(tid))&&"_top-app".equals(group(tid)),"default_group");
                Record r=new Record(i,m);
                boolean big=m=='C'||m=='D',reserve=m=='B'||m=='D';
                active=r;
                for(int j=0;j<WORKERS;j++)background(r,j,reserve);
                require(r.ready.await(2,TimeUnit.SECONDS)&&alive,"workers");
                if(big)selectBig();
                require(alive,"interrupted");
                r.mainGroup=group(tid);r.mainCpus=cpus(tid);r.mainNice=Process.getThreadPriority(tid);
                log("start "+i+" "+m+" "+r.mainGroup+" "+r.mainCpus+" "+r.mainNice+" "+
                    String.join(",",r.workerCpuset)+" "+Arrays.toString(r.nice).replace(" ",""));
                r.before=stats(tid);
                r.limit=ns()+5_000_000_000L;
                r.run=true;
                ui.post(()->{if(alive)Choreographer.getInstance().postFrameCallback(this);});
            }catch(Exception e){
                abort("start_"+e.getClass().getSimpleName()+"_"+(e instanceof IllegalStateException?e.getMessage():"env"));
            }
        },"controller").start();
    }
    public void doFrame(long frame){
        if(!alive)return;
        if(!hasWindowFocus()||hot){
            abort("guard");return;
        }
        long a=ns();
        long cpu=Debug.threadCpuTimeNanos();
        guardValue=mix(51,work);
        long used=Debug.threadCpuTimeNanos()-cpu;
        long delay=ns()-a;
        view.offset+=5;
        view.invalidate();
        if(phase<0){
            if(warmIndex>=50)costs[warmIndex-50]=used;
            if(++warmIndex==90){
                long base=q(costs,40,50);
                if(base<50000||base>40000000){abort("calibration");return;}
                work=1851906;
                log("ready "+work+" "+base);
                ui.postDelayed(()->next(0),500);return;
            }
        } else {
            Record r=active;
            if(r==null||ns()>r.limit){abort("overrun");return;}
            int k=r.count++;
            if(k>=0){
                r.vs[k]=frame; r.at[k]=a; r.busy[k]=used; r.physical[k]=delay;
                if(k+1==N){
                    r.stop=true;
                    r.elapsed=ns()-(r.limit-5_000_000_000L);
                    ui.postDelayed(()->finishPhase(r),180);
                    return;
                }
            }
        }
        Choreographer.getInstance().postFrameCallback(this);
    }
    void finishPhase(Record r){
        new Thread(()->{
            try{
                require(r.done.await(1,TimeUnit.SECONDS),"worker_end");
                int tid=Process.myPid();
                long[] end=stats(tid);
                boolean same=cpus(tid).equals(r.mainCpus);
                restore();
                require(same&&cpus(tid).equals("0-7"),"mask_change");
                int match=0,late=0,bad=0,gaps=0;
                long[] totals=new long[N],gap=new long[N-1];
                long sum=0;
                for(long jobs:r.jobs)sum+=jobs;
                synchronized(r){
                    for(int i=0;i<N;i++){
                        if(i!=0){
                            require(r.vs[i]>r.vs[i-1],"vsync");
                            gap[i-1]=r.at[i]-r.at[i-1];
                            if(gap[i-1]>25_000_000)gaps++;
                        }
                        for(int j=0;j<r.received;j++)if(r.ft[j]==r.vs[i]){
                            if(r.deadline[j]<=0||r.deadline[j]>200_000_000||r.total[j]<=0){bad++;break;}
                            totals[match++]=r.total[j];
                            if(r.total[j]>r.deadline[j])late++;
                            break;
                        }
                    }
                    int windowFrames=0,windowLate=0,windowInvalid=0,duplicates=0;
                    for(int j=0;j<r.received;j++){
                        if(r.ft[j]<r.vs[0]||r.ft[j]>r.vs[N-1])continue;
                        windowFrames++;
                        if(j>0&&r.ft[j]<=r.ft[j-1])duplicates++;
                        if(r.total[j]<=0||r.deadline[j]<=0||r.deadline[j]>200_000_000)windowInvalid++;
                        else if(r.total[j]>r.deadline[j])windowLate++;
                    }
                    log("window "+r.id+" "+r.mode+" "+windowFrames+" "+windowLate+" "+windowInvalid+" "+duplicates);
                    log("restored "+r.id+" "+cpus(tid));
                    if(match!=N || windowFrames!=N || windowLate!=late || bad!=0
                            || windowInvalid!=0 || duplicates!=0 || r.loss!=0){
                        abort("incomplete");return;
                    }
                    result[r.mode-'A']=match+" "+late+" "+q(totals,match,95)+" "+gaps+" "+
                        q(r.physical,N,50)+" "+sum+" "+r.elapsed;
                    log("phase "+r.id+" "+r.mode+" "+N+" "+match+" "+late+" "+bad+" "+r.loss+" "+
                        q(totals,match,50)+" "+q(totals,match,95)+" "+q(totals,match,100)+" "+
                        q(gap,N-1,95)+" "+q(gap,N-1,100)+" "+gaps+" "+
                        q(r.busy,N,50)+" "+q(r.physical,N,50)+" "+q(r.physical,N,95)+" "+
                        (r.at[N-1]-r.at[0])+" "+(end[0]-r.before[0])+" "+(end[1]-r.before[1])+" "+
                        (end[2]-r.before[2])+" "+(end[3]-r.before[3])+" "+sum+" "+r.elapsed);
                }
                active=null;
                ui.postDelayed(()->next(r.id+1),850);
            }catch(Exception e){
                abort("finish_"+e.getClass().getSimpleName());
            }
        },"phase-result").start();
    }
    final class Panel extends View {
        final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
        final int[] colors={0xffd0b49a,0xff80b8be,0xffbba3cc,0xff939c72,0xffef987b,0xff83a9d6};
        final String[] names={"Hillside","Still Water","First Snow","Moss","Heartwood","Daybreak"};
        Panel(){super(MainActivity.this);setBackgroundColor(0xff102336);}
        int offset;
        void label(Canvas c,String text,float x,float y,float size,int color){
            paint.setTextSize(size);paint.setColor(color); c.drawText(text,x,y,paint);
        }
        protected void onDraw(Canvas c){
            float scale=getWidth()/360f,h=getHeight()/scale;
            c.scale(scale,scale);
            label(c,"M8T   /   FRAME LAB",22,34,12,0xff7bd8cf);
            label(c,caption,22,76,25,0xfff1f6fa);
            label(c,zh?"模拟列表，未读取音乐。按返回键可停止。":"Synthetic list. Back stops the run.",22,104,13,0xffb4c8d4);
            paint.setColor(0xff365368); c.drawRect(22,122,338,125,paint);
            paint.setColor(0xff7bd8cf); c.drawRect(22,122,22+316*(phase+1f)/ORDER.length(),125,paint);
            c.clipRect(0,144,360,h);
            for(int row=0;row<18;row++){
                float y=148+row*79-offset%79; if(y>h)break;
                int idx=(row+offset/79)%6;
                paint.setColor(colors[idx]); c.drawRoundRect(22,y,82,y+60,6,6,paint);
                paint.setColor(0x44313c4d);
                for(int k=0;k<6;k++)c.drawCircle(40+idx*3,y+30,24-k*3,paint);
                paint.setColor(0xfffaf5e5); c.drawCircle(40+idx*3,y+30,4,paint);
                label(c,names[idx],99,y+25,17,0xfff5f8ff);
                label(c,"Studio collection",99,y+44,12,0xffa4bbc7);
                label(c,"04:21",293,y+35,14,0xffc7dae4);
            }
        }
    }
}
