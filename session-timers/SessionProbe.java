// SPDX-License-Identifier: MIT
import android.os.Process;
import java.io.BufferedReader;
import java.io.FileReader;
import java.util.Arrays;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.m8tcommunity.timers.SessionTimers;

/** Paired comparison using two stock Android pools. Reads this process's counters only. */
public final class SessionProbe implements Runnable {
    private static final TimeUnit MS = TimeUnit.MILLISECONDS;
    private final String label;
    private final ScheduledThreadPoolExecutor pool;
    private final long[] times = new long[8];
    private final int period;
    private int tid;
    private volatile int count;
    private ScheduledFuture<?> job;
    private long lo, hi;
    private long[] start, end;

    private static void check(boolean ok) {
        if (!ok) throw new IllegalStateException("Incomplete session test");
    }

    private SessionProbe(boolean session, int millis) {
        label = session ? "session" : "timeout";
        period = millis;
        if (session) {
            pool = (ScheduledThreadPoolExecutor) SessionTimers.open();
        } else {
            pool = new ScheduledThreadPoolExecutor(1);
            pool.setRemoveOnCancelPolicy(true);
            pool.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
            pool.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
            pool.allowCoreThreadTimeOut(true);
        }
        check(pool.getKeepAliveTime(MS) == 10);
    }

    public void run() {
        long now = System.nanoTime();
        int i = count;
        if (i == 0) tid = Process.myTid();
        check(tid == Process.myTid() && i < times.length);
        times[i] = now;
        count = i + 1;
    }

    private void begin() {
        job = pool.scheduleAtFixedRate(this, 250, period, MS);
        lo = Long.MIN_VALUE;
        hi = Long.MAX_VALUE;
        for (int i = 0; i < 12; i++) {
            long a = System.nanoTime();
            long left = job.getDelay(TimeUnit.NANOSECONDS);
            long b = System.nanoTime();
            check(left > 0 && count == 0);
            lo = Math.max(lo, a + left);
            hi = Math.min(hi, b + left);
        }
        check(lo <= hi && hi - lo < 100_000);
    }

    private long[] sample(int expected) throws Exception {
        check(count == expected && pool.getQueue().peek() == job && !job.isDone());
        try (BufferedReader r = new BufferedReader(new FileReader("/proc/self/task/" + tid + "/schedstat"))) {
            String[] values = r.readLine().trim().split("\\s+");
            check(count == expected && pool.getPoolSize() == 1);
            return new long[]{System.nanoTime(), Long.parseLong(values[0]), Long.parseLong(values[2])};
        }
    }

    private void finish() throws Exception {
        check(count == 8 && job.cancel(false) && pool.getQueue().isEmpty());
        long t = System.nanoTime();
        pool.shutdown();
        check(pool.awaitTermination(3, TimeUnit.SECONDS));
        long close = System.nanoTime() - t;
        for (int i = 0; i < times.length; i++) {
            times[i] -= lo + MS.toNanos((long) i * period);
            check(times[i] >= hi - lo);
        }
        System.out.println("{\"mode\":\"" + label + "\",\"period_ms\":" + period
                + ",\"elapsed_ns\":" + (end[0] - start[0]) + ",\"cpu_ns\":" + (end[1] - start[1])
                + ",\"schedules\":" + (end[2] - start[2]) + ",\"width_ns\":" + (hi - lo)
                + ",\"close_ns\":" + close + ",\"lag_upper_ns\":" + Arrays.toString(times) + "}");
    }

    public static void main(String[] args) throws Exception {
        int index = Integer.parseInt(args[0]);
        check(index >= 0 && index < 4);
        int period = (index == 0 || index == 3) ? 900 : 1100;
        SessionTimersTest.verify();
        SessionProbe a = new SessionProbe(index % 2 == 1, period);
        SessionProbe b = new SessionProbe(index % 2 == 0, period);
        try {
            a.begin();
            b.begin();
            Thread.sleep(250 + period * 3 / 2);
            a.start = a.sample(2);
            b.start = b.sample(2);
            Thread.sleep(6 * period);
            a.end = a.sample(8);
            b.end = b.sample(8);
            a.finish();
            b.finish();
        } finally {
            a.pool.shutdownNow();
            b.pool.shutdownNow();
        }
        System.out.println("SESSION_TIMERS_OK");
    }
}
