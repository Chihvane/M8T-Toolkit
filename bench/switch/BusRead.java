// SPDX-License-Identifier: MIT
import android.os.Debug;
import java.io.IOException;
import java.io.RandomAccessFile;

/** Read the SM6125 bus and CPU policy nodes. No settings, input, IPC or device identifiers. */
public final class BusRead {
    private static final String DDR="/sys/devices/system/cpu/bus_dcvs/DDR/";
    private static final String CPU="/sys/devices/system/cpu/";
    private static final String[] FILES={
        DDR+"cur_freq", DDR+"1b8e200.qcom,bwmon-ddr/cur_freq",
        DDR+"soc:qcom,memlat:ddr:gold/cur_freq", DDR+"soc:qcom,memlat:ddr:gold-compute/cur_freq",
        DDR+"soc:qcom,memlat:ddr:silver/cur_freq", DDR+"soc:qcom,memlat:ddr:silver-compute/cur_freq",
        CPU+"cpufreq/policy0/scaling_cur_freq", CPU+"cpufreq/policy4/scaling_cur_freq",
        CPU+"cpu4/core_ctl/active_cpus"
    };
    static int value(RandomAccessFile f,byte[] buf) throws IOException {
        f.seek(0);
        int n=f.read(buf);
        if(n<2||n>=buf.length||buf[n-1]!=10) throw new IOException("node size");
        int v=0;
        for(int j=0;j<n-1;j++){
            int digit=buf[j]-48;
            if(digit<0||digit>9||v>1000000) throw new IOException("node format");
            v=10*v+digit;
        }
        return v;
    }
    public static void main(String[] args) throws Exception {
        if(args.length!=0)throw new IllegalArgumentException();
        int count=200;
        int width=FILES.length;
        long[][] rows=new long[count][width+3];
        byte[] buf=new byte[32];
        RandomAccessFile[] inputs=new RandomAccessFile[width];
        try {
            for(int j=0;j<width;j++){
                inputs[j]=new RandomAccessFile(FILES[j],"r");
                value(inputs[j],buf);
            }
            long wall=System.currentTimeMillis();
            long begin=System.nanoTime();
            long start=Debug.threadCpuTimeNanos();
            for(int i=0;i<count;i++){
                long due=begin+i*20000000L;
                long remaining=due-System.nanoTime();
                if(remaining>0)Thread.sleep(remaining/1000000L,(int)(remaining%1000000L));
                long[] row=rows[i];
                row[0]=System.currentTimeMillis();
                row[1]=System.nanoTime();
                for(int j=0;j<width;j++)row[2+j]=value(inputs[j],buf);
                row[2+width]=System.nanoTime()-row[1];
            }
            long cpu=Debug.threadCpuTimeNanos()-start;
            StringBuilder out=new StringBuilder(count*130);
            for(long[] row:rows){
                out.append("bus");
                for(long v:row)out.append(' ').append(v);
                out.append('\n');
            }
            System.out.print(out.append("cpu ").append(cpu).append(' ').append(wall).append('\n'));
        } finally {
            for(RandomAccessFile f:inputs)if(f!=null)f.close();
        }
    }
}
