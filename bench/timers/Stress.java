// SPDX-License-Identifier: MIT
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Future;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

/** Public API regression checks. Run with the stock class and with the isolated candidate. */
public class Stress {
    private static final TimeUnit MS = TimeUnit.MILLISECONDS;
    private static final long LIMIT = 4000;
    private static final Runnable EMPTY = () -> {};
    private static String current;
    private static int passed;
    private static int checks;

    private interface Case {
        void run(ScheduledThreadPoolExecutor pool) throws Exception;
    }

    private static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(current + " / " + reason);
        checks++;
    }

    private static long elapsed(long start) {
        return TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - start);
    }

    private static void test(String name, Case test) throws Exception {
        current = name;
        ScheduledThreadPoolExecutor pool = new ScheduledThreadPoolExecutor(1);
        try {
            pool.setKeepAliveTime(10, MS);
            pool.allowCoreThreadTimeOut(true);
            test.run(pool);
        } finally {
            pool.shutdownNow();
            check(pool.awaitTermination(LIMIT, MS), "worker failed to terminate");
        }
        passed++;
    }

    private static void workers(ScheduledThreadPoolExecutor pool, int wanted) throws Exception {
        long start = System.nanoTime();
        while (pool.getPoolSize() != wanted && elapsed(start) < LIMIT) Thread.sleep(5);
        check(pool.getPoolSize() == wanted, "expected " + wanted + " workers, got " + pool.getPoolSize());
    }

    private static ScheduledFuture<?> distant(ScheduledThreadPoolExecutor pool) throws Exception {
        ScheduledFuture<?> item = pool.schedule(EMPTY, 1, TimeUnit.HOURS);
        // Let the worker enter a delayed wait across several original keep-alive intervals.
        Thread.sleep(65);
        check(pool.getPoolSize() == 1 && pool.getQueue().peek() == item, "distant head missing");
        return item;
    }

    private static void emptyAndReuse(ScheduledThreadPoolExecutor pool) throws Exception {
        check(pool.getQueue().isEmpty(), "queue not empty");
        check(pool.getKeepAliveTime(MS) == 10, "keep-alive changed");
        workers(pool, 0);
        check(pool.submit(() -> 17).get(LIMIT, MS) == 17, "worker not recreated");
        workers(pool, 0);
    }

    private static void removal(ScheduledThreadPoolExecutor pool, int mode) throws Exception {
        pool.setRemoveOnCancelPolicy(mode == 0);
        ScheduledFuture<?> item = distant(pool);
        try {
            if (mode == 2) {
                pool.getQueue().clear();
                check(!item.isDone(), "clear completed the task");
            } else {
                check(item.cancel(false) && item.isCancelled(), "cancel failed");
                if (mode == 1) {
                    check(pool.getQueue().contains(item), "missing item before purge");
                    pool.purge();
                }
            }
            emptyAndReuse(pool);
        } finally {
            item.cancel(false);
        }
    }

    private static void due(ScheduledThreadPoolExecutor pool) throws Exception {
        long start = System.nanoTime();
        ScheduledFuture<Long> done = pool.schedule(() -> System.nanoTime(), 120, MS);
        long when = done.get(LIMIT, MS);
        check(when - start >= MS.toNanos(120), "task fired early");
        emptyAndReuse(pool);
    }

    private static void preemption(ScheduledThreadPoolExecutor pool) throws Exception {
        pool.setRemoveOnCancelPolicy(true);
        ScheduledFuture<?> head = distant(pool);
        try {
            AtomicInteger order = new AtomicInteger();
            check(pool.submit(order::incrementAndGet).get(LIMIT, MS) == 1, "immediate task blocked");
            check(pool.schedule(order::incrementAndGet, 55, MS).get(LIMIT, MS) == 2,
                    "earlier deadline blocked");
            check(!head.isDone() && pool.getQueue().peek() == head, "distant head lost");
        } finally {
            head.cancel(false);
        }
        emptyAndReuse(pool);
    }

    private static void interrupt(ScheduledThreadPoolExecutor pool) throws Exception {
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch released = new CountDownLatch(1);
        CountDownLatch interrupted = new CountDownLatch(1);
        ScheduledFuture<?> queued = pool.schedule(EMPTY, 1, TimeUnit.HOURS);
        try {
            pool.execute(() -> {
                entered.countDown();
                try {
                    released.await(2 * LIMIT, MS);
                } catch (InterruptedException expected) {
                    interrupted.countDown();
                }
            });
            check(entered.await(LIMIT, MS), "task did not enter");
            List<Runnable> left = pool.shutdownNow();
            check(left.size() == 1 && left.get(0) == queued, "undrained delayed task");
            check(interrupted.await(LIMIT, MS), "active task not interrupted");
            check(pool.awaitTermination(LIMIT, MS), "shutdownNow timeout");
        } finally {
            released.countDown();
            queued.cancel(false);
        }
    }

    private static void shutdown(ScheduledThreadPoolExecutor pool, boolean execute) throws Exception {
        pool.setExecuteExistingDelayedTasksAfterShutdownPolicy(execute);
        AtomicInteger ran = new AtomicInteger();
        ScheduledFuture<?> item = pool.schedule(ran::incrementAndGet, execute ? 180 : 3600000, MS);
        try {
            Thread.sleep(40);
            pool.shutdown();
            check(pool.awaitTermination(LIMIT, MS), "shutdown timeout");
            check(item.isDone() && item.isCancelled() == !execute, "wrong future state");
            check(ran.get() == (execute ? 1 : 0), "wrong execution count");
        } finally {
            item.cancel(false);
        }
    }

    private static void resize(ScheduledThreadPoolExecutor pool) throws Exception {
        pool.setRemoveOnCancelPolicy(true);
        pool.setCorePoolSize(0);
        ScheduledFuture<?> head = distant(pool);
        try {
            for (int round = 0; round < 3; round++) {
                int size = 3 + round;
                CountDownLatch entered = new CountDownLatch(size);
                CountDownLatch open = new CountDownLatch(1);
                CountDownLatch completed = new CountDownLatch(24);
                AtomicInteger failures = new AtomicInteger();
                try {
                    pool.setCorePoolSize(size);
                    for (int i = 0; i < size; i++) pool.execute(() -> {
                        entered.countDown();
                        try {
                            if (!open.await(2 * LIMIT, MS)) failures.incrementAndGet();
                        } catch (InterruptedException ex) {
                            failures.incrementAndGet();
                        }
                    });
                    check(entered.await(LIMIT, MS), "did not grow to " + size);
                    pool.setCorePoolSize(round % 2);
                    for (int i = 0; i < 12; i++) {
                        pool.schedule(completed::countDown, 20 + i, MS);
                        pool.execute(completed::countDown);
                        ScheduledFuture<?> extra = pool.schedule(EMPTY, 30, TimeUnit.MINUTES);
                        check(extra.cancel(false), "queued cancellation failed");
                    }
                } finally {
                    open.countDown();
                }
                check(completed.await(LIMIT, MS), "lost immediate or delayed tasks");
                workers(pool, 1);
                check(failures.get() == 0, "resize interrupted active worker");
                check(pool.getQueue().size() == 1 && pool.getQueue().peek() == head, "head changed");
            }
        } finally {
            head.cancel(false);
        }
        emptyAndReuse(pool);
    }

    private static void timedPoll(ScheduledThreadPoolExecutor pool) throws Exception {
        // Poll in the only worker. Future.get bounds the check even if poll incorrectly calls take.
        pool.setRemoveOnCancelPolicy(true);
        ScheduledFuture<?> far = distant(pool);
        try {
            Future<Long> wait = pool.submit(new Callable<Long>() {
                public Long call() throws Exception {
                    long start = System.nanoTime();
                    Runnable value = pool.getQueue().poll(90, MS);
                    if (value != null) throw new AssertionError("poll returned a distant task");
                    return System.nanoTime() - start;
                }
            });
            check(wait.get(LIMIT, MS) >= MS.toNanos(90), "poll returned before timeout");
            Future<Boolean> delivery = pool.submit(() -> {
                AtomicInteger runs = new AtomicInteger();
                ScheduledFuture<?> next = pool.schedule(runs::incrementAndGet, 55, MS);
                try {
                    Runnable value = pool.getQueue().poll(LIMIT / 2, MS);
                    if (value != next) return false;
                    value.run();
                    return next.isDone() && runs.get() == 1;
                } finally {
                    next.cancel(false);
                }
            });
            check(delivery.get(LIMIT, MS), "poll lost newly due task");
            check(pool.getQueue().peek() == far && !far.isDone(), "poll disturbed original head");
        } finally {
            far.cancel(false);
        }
        emptyAndReuse(pool);
    }

    private static void toggleCoreTimeout(ScheduledThreadPoolExecutor pool) throws Exception {
        ScheduledFuture<?> far = distant(pool);
        try {
            pool.allowCoreThreadTimeOut(false);
            pool.getQueue().clear();
            Thread.sleep(90);
            check(pool.getQueue().isEmpty() && pool.getPoolSize() == 1, "core worker retired while protected");
            pool.allowCoreThreadTimeOut(true);
            workers(pool, 0);
        } finally {
            far.cancel(false);
        }
    }

    private static void extendKeepAlive(ScheduledThreadPoolExecutor pool) throws Exception {
        ScheduledFuture<?> far = distant(pool);
        try {
            pool.setKeepAliveTime(500, MS);
            Thread.sleep(100);
            pool.getQueue().clear();
            Thread.sleep(80);
            check(pool.getQueue().isEmpty() && pool.getPoolSize() == 1, "ignored longer keep-alive");
            workers(pool, 0);
        } finally {
            far.cancel(false);
        }
    }

    private static void publicTake(ScheduledThreadPoolExecutor pool) throws Exception {
        ScheduledFuture<?> far = distant(pool);
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch exited = new CountDownLatch(1);
        AtomicInteger interrupted = new AtomicInteger();
        Future<?> consumer = pool.submit(() -> {
            entered.countDown();
            try {
                pool.getQueue().take();
            } catch (InterruptedException expected) {
                interrupted.incrementAndGet();
            } finally {
                exited.countDown();
            }
        });
        try {
            check(entered.await(LIMIT, MS), "take did not start");
            Thread.sleep(60);
            check(pool.getQueue().peek() == far && !consumer.isDone(), "take consumed distant head");
            pool.getQueue().clear();
            check(!exited.await(120, MS), "public take returned after clear");
            check(consumer.cancel(true), "could not interrupt take");
            check(exited.await(LIMIT, MS) && interrupted.get() == 1, "take did not exit by interrupt");
        } finally {
            consumer.cancel(true);
            far.cancel(false);
        }
    }

    private static void lateShutdownPolicy(ScheduledThreadPoolExecutor pool) throws Exception {
        pool.setExecuteExistingDelayedTasksAfterShutdownPolicy(true);
        ScheduledFuture<?> far = distant(pool);
        try {
            pool.shutdown();
            check(!pool.awaitTermination(60, MS) && !far.isDone(), "delayed task lost on shutdown");
            pool.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
            check(pool.awaitTermination(LIMIT, MS), "late shutdown policy failed to stop worker");
            check(far.isCancelled() && pool.getQueue().isEmpty(), "late policy retained distant task");
        } finally {
            far.cancel(false);
        }
    }

    public static void main(String[] args) throws Exception {
        long start = System.nanoTime();
        try {
            test("removeOnCancel", p -> removal(p, 0));
            test("purge", p -> removal(p, 1));
            test("clear", p -> removal(p, 2));
            test("due", Stress::due);
            test("preemption", Stress::preemption);
            test("shutdownNow", Stress::interrupt);
            test("shutdownKeep", p -> shutdown(p, true));
            test("shutdownDrop", p -> shutdown(p, false));
            test("resize", Stress::resize);
            test("publicPoll", Stress::timedPoll);
            test("toggleCoreTimeout", Stress::toggleCoreTimeout);
            test("extendKeepAlive", Stress::extendKeepAlive);
            test("publicTake", Stress::publicTake);
            test("lateShutdownPolicy", Stress::lateShutdownPolicy);
            System.out.println("{\"ok\":true,\"tests\":" + passed + ",\"checks\":" + checks
                    + ",\"elapsed_ms\":" + elapsed(start) + "}");
        } catch (Exception | AssertionError error) {
            System.out.println("{\"ok\":false,\"tests\":" + passed + ",\"case\":\"" + current
                    + "\",\"error\":\"" + error.getClass().getSimpleName() + "\"}");
            throw error;
        }
    }
}
