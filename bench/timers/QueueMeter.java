// SPDX-License-Identifier: MIT
import android.os.Process;
import java.io.BufferedReader;
import java.io.FileReader;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

/** Compares idle scheduling, real dispatch times and worker retirement in this process only. */
public final class QueueMeter {
    private static final TimeUnit MS = TimeUnit.MILLISECONDS;
    private static final AtomicInteger unexpected = new AtomicInteger();
    private static void require(boolean ok) {
        if (!ok) throw new IllegalStateException("Invalid scheduling trial");
    }
    private static long now() { return System.nanoTime(); }
    private static final class Sample implements ThreadFactory {
        final String id;
        final ScheduledThreadPoolExecutor pool;
        final CountDownLatch started = new CountDownLatch(1);
        final List<Long> lag = new ArrayList<>();
        volatile int tid;
        volatile Thread worker;
        ScheduledFuture<?> head;
        long[] start, end;
        long cancelExit, emptyExit;
        Sample(String label, int cores, boolean expire, int explicit) {
            id = label;
            pool = new ScheduledThreadPoolExecutor(cores, this);
            pool.setRemoveOnCancelPolicy(true);
            if (explicit > 0) pool.setKeepAliveTime(explicit, MS);
            if (expire) pool.allowCoreThreadTimeOut(true);
        }
        public Thread newThread(Runnable run) {
            Thread t = new Thread(() -> {
                tid = Process.myTid();
                started.countDown();
                run.run();
            }, "M8T-" + id);
            t.setDaemon(true);
            worker = t;
            return t;
        }
        void begin() throws Exception {
            head = pool.schedule(() -> { unexpected.incrementAndGet(); }, 1, TimeUnit.HOURS);
            require(started.await(4, TimeUnit.SECONDS));
        }
        long[] read() throws Exception {
            require(worker.isAlive() && head == pool.getQueue().peek() && pool.getPoolSize() == 1);
            try (BufferedReader r = new BufferedReader(new FileReader("/proc/self/task/" + tid + "/schedstat"))) {
                String[] p = r.readLine().trim().split("\\s+");
                return new long[]{now(), Long.parseLong(p[0]), Long.parseLong(p[2]), tid};
            }
        }
        void dispatch(int delay) throws Exception {
            long deadline = now() + MS.toNanos(delay);
            long actual = pool.schedule(() -> Long.valueOf(now()), delay, MS).get(4, TimeUnit.SECONDS);
            require(actual >= deadline && head == pool.getQueue().peek() && !head.isDone());
            lag.add(actual - deadline);
        }
        void finish() throws Exception {
            require(end[3] == start[3] && worker.isAlive() && !head.isDone());
            // Allow several default timeouts with only a distant head pending.
            Thread.sleep(55);
            Thread original = worker;
            long before = now();
            require(head.cancel(false));
            require(pool.getQueue().isEmpty());
            if (id.equals("normal")) {
                Thread.sleep(30);
                require(worker.isAlive());
                cancelExit = emptyExit = -1;
            } else {
                original.join(3500);
                cancelExit = now() - before;
                require(!original.isAlive() && pool.getPoolSize() == 0);
                long lastRun = pool.submit(() -> Long.valueOf(now())).get(4, TimeUnit.SECONDS);
                Thread fresh = worker;
                require(original != fresh);
                fresh.join(3500);
                emptyExit = now() - lastRun;
                require(!fresh.isAlive() && pool.getPoolSize() == 0);
            }
            require(end[0] > start[0] && end[1] >= start[1] && end[2] >= start[2] && lag.size() == 24);
            System.out.println("{\"mode\":\""+id+"\",\"elapsed_ns\":"+(end[0]-start[0])
                    +",\"cpu_ns\":"+(end[1]-start[1])+",\"schedules\":"+(end[2]-start[2])
                    +",\"keep_ms\":"+pool.getKeepAliveTime(MS)+",\"cancel_ns\":"+cancelExit
                    +",\"empty_ns\":"+emptyExit+",\"lag_ns\":"+lag+"}");
        }
    }
    public static void main(String[] args) throws Exception {
        int rotation = Integer.parseInt(args[0]);
        List<Sample> group = new ArrayList<>();
        group.add(new Sample("normal",1,false,0));
        group.add(new Sample("expire",1,true,0));
        group.add(new Sample("zero",0,false,0));
        group.add(new Sample("explicit",1,true,10));
        group.add(new Sample("longer",1,true,1000));
        Collections.rotate(group,rotation);
        try {
            for (Sample s : group) s.begin();
            Thread.sleep(1250);
            for (Sample s : group) s.start = s.read();
            Thread.sleep(6000);
            for (Sample s : group) s.end = s.read();
            for (int i=0; i<24; i++) {
                for (Sample s : group) s.dispatch((i%2)*25);
            }
            for (Sample s : group) s.finish();
            require(unexpected.get()==0);
        } finally {
            for (Sample s : group) s.pool.shutdownNow();
            for (Sample s : group) require(s.pool.awaitTermination(4,TimeUnit.SECONDS));
        }
        System.out.println("{\"completed\":120,\"unexpected\":0}");
    }
}
