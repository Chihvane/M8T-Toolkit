// SPDX-License-Identifier: MIT
import android.os.Debug;
import android.os.SystemClock;
import android.system.Os;
import android.system.OsConstants;
import java.io.FileDescriptor;

/** M8T V1.76, read-only. No app/process list, per-app data, device ID or log access. */
public final class CoreWindow {
    private static final String CPU="/sys/devices/system/cpu/";
    private static final String CTL=CPU+"cpu4/core_ctl/";
    private static final String[] NODES={CTL+"active_cpus",CTL+"need_cpus"};
    private static final byte[] BUFFER=new byte[32];
    private static int number(FileDescriptor file) throws Exception {
        int n=Os.pread(file,BUFFER,0,BUFFER.length,0L);
        int value=0;
        if(n<2||n>12||BUFFER[n-1]!=10)throw new IllegalArgumentException();
        for(int i=0;i<n-1;i++){
            if(BUFFER[i]<48||BUFFER[i]>57)throw new IllegalArgumentException();
            value=value*10+BUFFER[i]-48;
        }
        return value;
    }
    public static void main(String[] args)throws Exception {
        if(args.length!=0||!"Shanling_M8T".equals(android.os.Build.DEVICE)||
            !"1.76".equals(android.os.Build.DISPLAY)||android.os.Process.myUid()!=2000)return;
        final int n=81;
        int[][] samples=new int[n][NODES.length];
        long[] timestamps=new long[n], readings=new long[n];
        FileDescriptor[] fd=new FileDescriptor[NODES.length];
        for(int i=0;i<fd.length;i++)fd[i]=Os.open(NODES[i],OsConstants.O_RDONLY|OsConstants.O_CLOEXEC,0);
        for(int j=0;j<4;j++)for(FileDescriptor file:fd)number(file);
        long base=SystemClock.elapsedRealtimeNanos(), stamp=System.currentTimeMillis();
        long cpu=Debug.threadCpuTimeNanos();
        for(int i=0;i<n;i++){
            long rem=base+i*25_000_000L-SystemClock.elapsedRealtimeNanos();
            if(rem>0)Thread.sleep(rem/1_000_000,(int)(rem%1_000_000));
            timestamps[i]=SystemClock.elapsedRealtimeNanos()-base;
            for(int j=0;j<NODES.length;j++)samples[i][j]=number(fd[j]);
            readings[i]=SystemClock.elapsedRealtimeNanos()-base-timestamps[i];
        }
        long cost=Debug.threadCpuTimeNanos()-cpu;
        long end=System.currentTimeMillis();
        for(FileDescriptor file:fd)Os.close(file);
        StringBuilder s=new StringBuilder(13000);
        s.append("clock ").append(stamp).append(" ").append(end).append(" ").append(cost).append("\n");
        for(int i=0;i<n;i++){
            s.append("core ").append(timestamps[i]/1000).append(' ').append(readings[i]/1000);
            for(int v:samples[i])s.append(" ").append(v);
            s.append("\n");
        }
        System.out.print(s.toString());
    }
}
