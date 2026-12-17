// SPDX-License-Identifier: MIT
import android.os.Process;
import java.io.BufferedReader;
import java.io.FileReader;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

/** One real callback per second. Measures this process's own workers. */
public final class Pulse {
    private static final long SECOND = 1_000_000_000L;
    private static final TimeUnit NS = TimeUnit.NANOSECONDS;
    private static final TimeUnit MS = TimeUnit.MILLISECONDS;

    private static void require(boolean ok) {
        if (!ok) throw new IllegalStateException("Incomplete pulse trial");
    }

    private static final class Pool implements Runnable {
        final String mode;
        final ScheduledThreadPoolExecutor pool;
        final long[] arrivals = new long[8];
        volatile int count;
        int tid;
        ScheduledFuture<?> job;
        long lower, upper;
        long[] start, end;

        Pool(String label, int cores, boolean expire, int millis) {
            mode = label;
            pool = new ScheduledThreadPoolExecutor(cores);
            pool.setRemoveOnCancelPolicy(true);
            if (millis > 0) pool.setKeepAliveTime(millis, MS);
            if (expire) pool.allowCoreThreadTimeOut(true);
        }

        public void run() {
            long t = System.nanoTime();
            int i = count;
            if (i == 0) tid = Process.myTid();
            require(tid == Process.myTid() && i < arrivals.length);
            arrivals[i] = t;
            count = i + 1;
        }

        void begin() {
            job = pool.scheduleAtFixedRate(this, 250, 1000, MS);
            // Intersect bounds on the initial deadline before the first callback.
            lower = Long.MIN_VALUE;
            upper = Long.MAX_VALUE;
            for (int i = 0; i < 12; i++) {
                long a = System.nanoTime();
                long left = job.getDelay(NS);
                long b = System.nanoTime();
                require(left > 0 && count == 0);
                lower = Math.max(lower, a + left);
                upper = Math.min(upper, b + left);
            }
            require(lower <= upper && upper - lower < 100_000);
        }

        long[] sample(int expected) throws Exception {
            require(count == expected && !job.isDone() && job == pool.getQueue().peek());
            require(pool.getPoolSize() == 1);
            try (BufferedReader r = new BufferedReader(new FileReader("/proc/self/task/" + tid + "/schedstat"))) {
                String[] row = r.readLine().trim().split("\\s+");
                require(count == expected);
                return new long[]{System.nanoTime(), Long.parseLong(row[0]), Long.parseLong(row[2])};
            }
        }

        void finish() {
            require(count == 8 && job.cancel(false) && pool.getQueue().isEmpty());
            List<Long> lag = new ArrayList<>();
            for (int i = 0; i < arrivals.length; i++) {
                require(arrivals[i] >= upper + i * SECOND);
                lag.add(arrivals[i] - lower - i * SECOND);
            }
            require(start[0] >= arrivals[1] && start[0] < arrivals[2] && end[0] >= arrivals[7]);
            System.out.println("{\"mode\":\"" + mode + "\",\"keep_ms\":" + pool.getKeepAliveTime(MS)
                    + ",\"elapsed_ns\":" + (end[0] - start[0]) + ",\"cpu_ns\":" + (end[1] - start[1])
                    + ",\"schedules\":" + (end[2] - start[2]) + ",\"width_ns\":" + (upper - lower)
                    + ",\"lag_upper_ns\":" + lag + "}");
        }
    }

    public static void main(String[] args) throws Exception {
        List<Pool> group = new ArrayList<>();
        group.add(new Pool("normal", 1, false, 0));
        group.add(new Pool("expire", 1, true, 0));
        group.add(new Pool("zero", 0, false, 0));
        group.add(new Pool("explicit", 1, true, 10));
        group.add(new Pool("longer", 1, true, 5000));
        Collections.rotate(group, Integer.parseInt(args[0]));
        try {
            for (Pool p : group) p.begin();
            Thread.sleep(1700);
            for (Pool p : group) p.start = p.sample(2);
            Thread.sleep(6000);
            for (Pool p : group) p.end = p.sample(8);
            for (Pool p : group) p.finish();
        } finally {
            for (Pool p : group) p.pool.shutdownNow();
            for (Pool p : group) require(p.pool.awaitTermination(3, TimeUnit.SECONDS));
        }
        System.out.println("{\"callbacks\":40,\"measured\":30}");
    }
}
