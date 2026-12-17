// SPDX-License-Identifier: MIT
import android.os.Process;
import android.system.Os;
import android.os.SystemClock;
import java.io.BufferedReader;
import java.io.FileReader;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

/** One-shot shell control for Android 13. Reads only this process's scheduler counters. */
public final class SlackCheck {
    private static final int ROWS = 7;
    private static final int ROUNDS = 3;
    private static final int JOBS = 12;
    private static final AtomicInteger unexpected = new AtomicInteger();

    private static final class Pool implements ThreadFactory {
        final String name;
        final ScheduledThreadPoolExecutor exec;
        final CountDownLatch ready = new CountDownLatch(1);
        final ScheduledFuture<?> far;
        volatile int tid, before, applied, observed, restored, nice;
        final boolean background;
        volatile Thread worker;
        final int request;

        static int getSlack() throws Exception {
            return Os.prctl(30, 0, 0, 0, 0);
        }

        static void setSlack(int nanos) throws Exception {
            require(nanos > 0 && Os.prctl(29, nanos, 0, 0, 0) == 0 && getSlack() == nanos);
        }
        long[] start;
        final long[] dispatch = new long[JOBS];
        final long[] response = new long[JOBS];

        Pool(String label, boolean bg, int nanos, int keepMs, boolean expire) {
            name = label;
            request = nanos;
            background = bg;
            exec = new ScheduledThreadPoolExecutor(1, this);
            exec.setKeepAliveTime(keepMs, TimeUnit.MILLISECONDS);
            if (expire) exec.allowCoreThreadTimeOut(true);
            far = exec.schedule(new Runnable() {
                public void run() { unexpected.incrementAndGet(); }
            }, 1, TimeUnit.HOURS);
        }

        public Thread newThread(final Runnable task) {
            Thread t = new Thread(new Runnable() {
                public void run() {
                    // The calling thread is a new, short-lived worker in this process.
                    try {
                        tid = Process.myTid();
                        before = getSlack();
                        require(before > 0);
                        try {
                            if (background) Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND);
                            nice = Process.getThreadPriority(tid);
                            observed = getSlack();
                            if (request > 0) setSlack(request);
                            applied = getSlack();
                            ready.countDown();
                            task.run();
                            require(applied == getSlack());
                        } finally {
                            if (getSlack() != before) setSlack(before);
                            restored = getSlack();
                        }
                    } catch (Exception e) {
                        throw new IllegalStateException(e);
                    }
                }
            }, "timer-" + name);
            require(worker == null);
            worker = t;
            t.setDaemon(true);
            return t;
        }

        long[] read() throws Exception {
            require(exec.getPoolSize() == 1 && exec.getQueue().size() == 1 && !far.isDone());
            String prefix = "/proc/self/task/" + tid + "/";
            long[] v = new long[6];
            v[0] = tid;
            try (BufferedReader in = new BufferedReader(new FileReader(prefix + "schedstat"))) {
                String[] parts = in.readLine().trim().split("\\s+");
                for (int i = 0; i < 3; i++) v[1+i] = Long.parseLong(parts[i]);
            }
            v[4] = -1;
            try (BufferedReader in = new BufferedReader(new FileReader(prefix + "status"))) {
                String line;
                while ((line = in.readLine()) != null) {
                    if (line.startsWith("voluntary_ctxt_switches:"))
                        v[4] = Long.parseLong(line.substring(line.indexOf(':')+1).trim());
                }
            }
            require(v[4]>=0 && v[0]==tid);
            v[5] = SystemClock.elapsedRealtimeNanos();
            return v;
        }

        void report(int run) throws Exception {
            long[] end = read();
            require(end[0] == start[0]);
            StringBuilder line = new StringBuilder("idle " + run + " " + name + " "
                + exec.getCorePoolSize() + " " + (exec.allowsCoreThreadTimeOut()?1:0)
                + " " + exec.getKeepAliveTime(TimeUnit.MICROSECONDS));
            for (int i=1;i<end.length;i++) line.append(" ").append(end[i]-start[i]);
            System.out.println(line);
        }

        void timing(final int k, final CountDownLatch done) {
            // Put an earlier deadline into a queue with a pending one-hour task.
            final long delay = (k % 2 == 0 ? 0L : 25000000L);
            final long begin = System.nanoTime();
            exec.schedule(new Runnable() {
                public void run() {
                    long ns = System.nanoTime() - begin - delay;
                    if (delay == 0) dispatch[k/2] = ns;
                    else response[k/2] = ns;
                    done.countDown();
                }
            }, delay, TimeUnit.NANOSECONDS);
        }

        void finish(int run) throws Exception {
            require(far.cancel(false));
            exec.purge();
            require(exec.getQueue().isEmpty());
            exec.shutdown();
            require(exec.awaitTermination(2, TimeUnit.SECONDS));
            worker.join(1500);
            require(!worker.isAlive() && restored == before && exec.getCompletedTaskCount() == 2*JOBS);
            System.out.println("slack "+run+" "+name+" "+nice+" "+before+" "+observed+" "
                +applied+" "+restored);
            for (int i = 0; i < JOBS; i++) {
                System.out.println("jobs "+run+" "+name+" "+i+" "+dispatch[i]+" "+response[i]);
            }
        }
    }

    private static void require(boolean ok) {
        if (!ok) throw new IllegalStateException("incomplete control");
    }

    private static void run(int trial) throws Exception {
        Pool[] pools = new Pool[ROWS];
        try {
            for (int i = 0; i < ROWS; i++) {
                int n = (i + 3 * trial) % ROWS;
                switch (n) {
                    case 0: pools[i] = new Pool("base", false, 0, 10, true); break;
                    case 1: pools[i] = new Pool("bg", true, 0, 10, true); break;
                    case 2: pools[i] = new Pool("bg50us", true, 50000, 10, true); break;
                    case 3: pools[i] = new Pool("bg5ms", true, 5000000, 10, true); break;
                    case 4: pools[i] = new Pool("bg40ms", true, 40000000, 10, true); break;
                    case 5: pools[i] = new Pool("bg1s", true, 50000, 1000, true); break;
                    case 6: pools[i] = new Pool("bgcore", true, 50000, 10, false); break;
                }
            }
            for (Pool p : pools) require(p.ready.await(2,TimeUnit.SECONDS));
            Thread.sleep(1200);
            for (Pool p : pools) p.start = p.read();
            Thread.sleep(11000);
            for (Pool p : pools) p.report(trial);
            for (int k=0;k<2*JOBS;k++) {
                CountDownLatch done = new CountDownLatch(ROWS);
                for (int i=0;i<ROWS;i++) pools[(i+k)%ROWS].timing(k,done);
                require(done.await(2,TimeUnit.SECONDS));
                Thread.sleep(40);
            }
            for (Pool p : pools) p.finish(trial);
        } finally {
            for (Pool p : pools) if (p!=null) p.exec.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        require(Process.myUid()==2000 && android.os.Build.VERSION.SDK_INT==33 && args.length==0);
        for(int i=0;i<ROUNDS;i++) run(i);
        require(unexpected.get()==0);
        System.out.println("complete 3 7 504 0");
    }
}
