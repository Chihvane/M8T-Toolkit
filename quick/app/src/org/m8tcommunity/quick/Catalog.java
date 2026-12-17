// SPDX-License-Identifier: MIT
package org.m8tcommunity.quick;

import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.drawable.Drawable;
import android.os.LocaleList;
import android.os.Process;
import android.os.UserHandle;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** Current-user launcher entries. A snapshot lives only as long as its caller keeps it. */
public final class Catalog {
    private Catalog() {}

    public static final class Entry {
        public final String label, pkg;
        public final ComponentName component;
        public final Drawable icon;
        public final boolean player;
        public final int uid;
        private final int rank;

        private Entry(PackageManager pm, ResolveInfo info, ComponentName name) {
            component = name;
            pkg = name.getPackageName();
            ApplicationInfo app = info.activityInfo.applicationInfo;
            uid = app.uid;
            rank = Order.rank(pkg, app.category == ApplicationInfo.CATEGORY_AUDIO);
            player = Order.player(rank);
            String title;
            try {
                title = Order.label(info.loadLabel(pm), pkg);
            } catch (RuntimeException unavailable) {
                title = pkg;
            }
            label = title;
            Drawable image = null;
            try {
                image = info.loadIcon(pm);
            } catch (RuntimeException unavailable) {
                // A broken resource or an uninstall during enumeration must not hide other apps.
            }
            icon = image != null ? image : pm.getDefaultActivityIcon();
        }
    }

    private static Intent launcher() {
        return new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
    }

    private static ComponentName allowed(Context context, ResolveInfo info) {
        ActivityInfo a = info == null ? null : info.activityInfo;
        if (a == null || !a.exported || !a.enabled || a.name == null || a.name.isEmpty()
                || a.packageName == null || a.packageName.isEmpty()
                || a.packageName.equals(context.getPackageName())) return null;
        ApplicationInfo app = a.applicationInfo;
        if (app == null || !app.enabled || !a.packageName.equals(app.packageName)
                || (app.flags & ApplicationInfo.FLAG_INSTALLED) == 0
                || (app.flags & ApplicationInfo.FLAG_SUSPENDED) != 0
                || !Process.myUserHandle().equals(UserHandle.getUserHandleForUid(app.uid))) return null;
        if (a.permission != null && !a.permission.isEmpty()
                && context.checkSelfPermission(a.permission) != PackageManager.PERMISSION_GRANTED) {
            return null;
        }
        // FLAG_STOPPED is normal after installation or a force-stop. A user tap can start the app.
        return new ComponentName(a.packageName, a.name);
    }

    /** Call off the main thread. No cache, launch, package scan or profile traversal. */
    public static List<Entry> load(Context context) {
        PackageManager pm = context.getPackageManager();
        List<ResolveInfo> matches;
        try {
            matches = pm.queryIntentActivities(launcher(), 0);
        } catch (RuntimeException unavailable) {
            return Collections.emptyList();
        }
        List<Entry> entries = new ArrayList<>();
        Set<ComponentName> seen = new HashSet<>();
        for (ResolveInfo info : matches) {
            try {
                ComponentName name = allowed(context, info);
                if (name != null && seen.add(name)) entries.add(new Entry(pm, info, name));
            } catch (RuntimeException unavailable) {
                // Continue with the remaining entries if a package changed during this query.
            }
        }
        LocaleList locales = context.getResources().getConfiguration().getLocales();
        Order order = new Order(locales.isEmpty() ? Locale.getDefault() : locales.get(0));
        entries.sort((a, b) -> order.compare(a.rank, a.label, a.pkg, a.component.getClassName(),
                                            b.rank, b.label, b.pkg, b.component.getClassName()));
        return Collections.unmodifiableList(entries);
    }

    /** Revalidate a user-selected launcher entry and build a fresh explicit intent without extras. */
    public static Intent checkedIntent(Context context, ComponentName name, int uid) {
        if (context == null || name == null || uid < 0) return null;
        try {
            // Query the launcher filter again. An explicit component lookup would bypass it.
            String pkg = name.getPackageName();
            if (pkg.isEmpty() || name.getClassName().isEmpty()) return null;
            Intent check = launcher().setPackage(pkg);
            for (ResolveInfo info : context.getPackageManager().queryIntentActivities(check, 0)) {
                ComponentName current = allowed(context, info);
                if (!name.equals(current) || uid != info.activityInfo.applicationInfo.uid) continue;
                return launcher().setComponent(current)
                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
            }
        } catch (RuntimeException unavailable) {
            // Never fall back to another component if the selection becomes unavailable.
        }
        return null;
    }

    /** Only call in response to a deliberate tap. */
    public static boolean open(Context context, Entry entry) {
        if (entry == null) return false;
        Intent target = checkedIntent(context, entry.component, entry.uid);
        if (target == null) return false;
        try {
            context.startActivity(target);
            return true;
        } catch (RuntimeException unavailable) {
            return false;
        }
    }
}
