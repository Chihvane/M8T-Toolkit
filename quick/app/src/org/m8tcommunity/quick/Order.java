// SPDX-License-Identifier: MIT
package org.m8tcommunity.quick;

import java.text.Collator;
import java.util.Locale;

/** One collator per load. Collator instances are not safe to share between threads. */
final class Order {
    private static final String[] PLAYERS = {
        "com.tencent.qqmusic", "com.apple.android.music", "com.apple.android.music.classical",
        "com.aspiro.tidal", "com.spotify.music", "com.netease.cloudmusic",
        "com.shanling.MusicApp", "com.kugou.android", "com.kugou.viper",
        "cn.kuwo.player", "com.tencent.freemusic", "com.qobuz.music",
        "com.google.android.apps.youtube.music", "com.maxmpz.audioplayer", "com.hiby.music"
    };
    private final Collator names;

    Order(Locale locale) {
        names = Collator.getInstance(locale);
    }

    static int rank(String pkg, boolean audio) {
        for (int i = 0; i < PLAYERS.length; i++) {
            if (PLAYERS[i].equals(pkg)) return i;
        }
        return audio ? PLAYERS.length : PLAYERS.length + 1;
    }

    static boolean player(int rank) {
        return rank <= PLAYERS.length;
    }

    // Keep launcher tiles to a single line and discard embedded direction overrides.
    static String label(CharSequence text, String fallback) {
        if (text == null) return fallback;
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < text.length() && out.length() < 128; ) {
            int cp = Character.codePointAt(text, i);
            i += Character.charCount(cp);
            if ((cp >= 0x202a && cp <= 0x202e) || (cp >= 0x2066 && cp <= 0x2069)) continue;
            if (Character.isISOControl(cp) || cp == 0x2028 || cp == 0x2029) cp = ' ';
            out.appendCodePoint(cp);
        }
        String value = out.toString().trim();
        return value.isEmpty() ? fallback : value;
    }

    int compare(int aRank, String aLabel, String aPackage, String aClass,
                int bRank, String bLabel, String bPackage, String bClass) {
        int result = Integer.compare(aRank, bRank);
        if (result == 0) result = names.compare(aLabel, bLabel);
        if (result == 0) result = aPackage.compareTo(bPackage);
        return result != 0 ? result : aClass.compareTo(bClass);
    }
}
