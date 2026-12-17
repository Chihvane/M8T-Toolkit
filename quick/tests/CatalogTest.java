// SPDX-License-Identifier: MIT
package org.m8tcommunity.quick;

import java.text.Collator;
import java.util.Locale;

/** Host-side Java 8 tests for ordering and labels. Does not require the Android SDK. */
public final class CatalogTest {
    private static void check(boolean condition) {
        if (!condition) throw new AssertionError();
    }

    public static void main(String[] args) {
        String[] players = {"com.tencent.qqmusic", "com.apple.android.music",
            "com.apple.android.music.classical", "com.aspiro.tidal", "com.spotify.music",
            "com.netease.cloudmusic", "com.shanling.MusicApp", "com.kugou.android",
            "com.kugou.viper", "cn.kuwo.player", "com.tencent.freemusic"};
        int previous = -1;
        for (String pkg : players) {
            int rank = Order.rank(pkg, false);
            check(Order.player(rank) && rank > previous && rank == Order.rank(pkg, true));
            previous = rank;
        }
        int audio = Order.rank("example.player", true);
        int normal = Order.rank("example.other", false);
        check(Order.player(audio) && !Order.player(normal) && previous < audio && audio < normal);
        check(Order.rank("com.tencent.qqmusic.other", false) == normal);
        check(Order.label(null, "pkg").equals("pkg"));
        check(Order.label(" \t\u202e\n", "pkg").equals("pkg"));
        check(Order.label("  音乐\n播放器\u2066 ", "pkg").equals("音乐 播放器"));
        for (Locale locale : new Locale[]{Locale.CHINA, Locale.US}) {
            Order o = new Order(locale);
            check(o.compare(audio, "Z", "z", "z", normal, "A", "a", "a") < 0);
            check(o.compare(normal, "Same", "pkg", "A", normal, "Same", "pkg", "B") < 0);
            check(o.compare(normal, "Same", "a", "Z", normal, "Same", "b", "A") < 0);
            check(o.compare(normal, "Same", "a", "A", normal, "Same", "a", "A") == 0);
            int local = Collator.getInstance(locale).compare("唱片", "音乐");
            int actual = o.compare(normal, "唱片", "a", "A", normal, "音乐", "a", "A");
            check(Integer.signum(local) == Integer.signum(actual));
        }
        System.out.println("Catalog ordering and label tests passed");
    }
}
