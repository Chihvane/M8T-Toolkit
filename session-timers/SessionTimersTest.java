// SPDX-License-Identifier: MIT
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.m8tcommunity.timers.SessionTimers;

/** Bounded lifecycle checks for the JVM and Android 13. */
public final class SessionTimersTest {
    private static final TimeUnit SEC = TimeUnit.SECONDS;

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static void cleanup(ScheduledExecutorService timer) throws InterruptedException {
        timer.shutdownNow();
        check(timer.awaitTermination(4, SEC), "worker leaked");
    }

    public static void verify() throws Exception {
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        ScheduledExecutorService timer = SessionTimers.open();
        try {
            ScheduledThreadPoolExecutor pool = (ScheduledThreadPoolExecutor) timer;
            check(pool.getCorePoolSize() == 1 && !pool.allowsCoreThreadTimeOut(), "worker policy");
            check(pool.getRemoveOnCancelPolicy(), "cancel policy");
            check(!pool.getExecuteExistingDelayedTasksAfterShutdownPolicy()
                    && !pool.getContinueExistingPeriodicTasksAfterShutdownPolicy(), "shutdown policy");

            ScheduledFuture<?> removed = timer.schedule(() -> {}, 1, TimeUnit.HOURS);
            check(pool.getQueue().contains(removed), "missing delayed task");
            check(removed.cancel(false) && !pool.getQueue().contains(removed), "cancel retained task");

            CountDownLatch ticks = new CountDownLatch(2);
            ScheduledFuture<?> periodic = timer.scheduleWithFixedDelay(
                    ticks::countDown, 0, 10, TimeUnit.MILLISECONDS);
            check(ticks.await(4, SEC), "periodic task did not repeat");
            Thread worker = timer.submit(Thread::currentThread).get(4, SEC);
            ScheduledFuture<?> later = timer.schedule(() -> {}, 1, TimeUnit.HOURS);
            Future<Thread> running = timer.submit(() -> {
                started.countDown();
                check(release.await(8, SEC), "release timeout");
                check(!Thread.currentThread().isInterrupted(), "running task interrupted");
                return Thread.currentThread();
            });
            check(started.await(4, SEC), "worker did not start");
            // The running task holds the only worker, so the next tick must be queued.
            check(pool.getQueue().contains(periodic) && pool.getQueue().contains(later), "queue");
            check(pool.getLargestPoolSize() == 1, "serial execution");
            timer.shutdown();
            check(periodic.isCancelled() && later.isCancelled(), "shutdown left tasks pending");
            try {
                timer.execute(() -> {});
                throw new AssertionError("accepted work after shutdown");
            } catch (RejectedExecutionException expected) {
                // The old session cannot be reused.
            }
            release.countDown();
            check(running.get(4, SEC) == worker, "worker changed within session");
            check(timer.awaitTermination(4, SEC) && pool.getQueue().isEmpty(), "shutdown incomplete");
        } finally {
            release.countDown();
            cleanup(timer);
        }

        ScheduledExecutorService next = SessionTimers.open();
        try {
            check(next != timer && next.submit(() -> 42).get(4, SEC) == 42, "independent session");
        } finally {
            cleanup(next);
        }
    }

    public static void main(String[] args) throws Exception {
        verify();
        System.out.println("SESSION_TIMERS_OK");
    }
}
