// SPDX-License-Identifier: MIT
package org.m8tcommunity.timers;

import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledThreadPoolExecutor;

/**
 * A single serial worker for short, non-critical tasks within one bounded session.
 * Its owner must call shutdown() when the session ends. Pending future work is
 * discarded on shutdown. Running or already eligible work may still finish.
 * Never use this queue as an audio clock or for work that must survive shutdown.
 */
public final class SessionTimers {
    private SessionTimers() {}

    /** Open one independently owned queue. Reuse it across the session. */
    public static ScheduledExecutorService open() {
        ScheduledThreadPoolExecutor pool = new ScheduledThreadPoolExecutor(1);
        pool.allowCoreThreadTimeOut(false);
        pool.setRemoveOnCancelPolicy(true);
        pool.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
        pool.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
        return pool;
    }
}
