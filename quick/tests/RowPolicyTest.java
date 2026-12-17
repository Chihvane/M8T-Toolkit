// SPDX-License-Identifier: MIT
package org.m8tcommunity.quick;

/** Standalone Java 8 tests. No device or Android classes required. */
public final class RowPolicyTest {
    private static void check(boolean condition, String name) {
        if (!condition) throw new AssertionError(name);
    }

    public static void main(String[] args) {
        String qq = "com.tencent.qqmusic";
        String music = "com.apple.android.music";
        String classical = "com.apple.android.music.classical";
        check(RowPolicy.LIMIT == 3, "slot limit");
        check(RowPolicy.allowed(new String[]{qq, music}), "two apps");
        check(RowPolicy.allowed(new String[]{qq, music, classical}), "similar package names");
        check(!RowPolicy.allowed(null), "missing selection");
        check(!RowPolicy.allowed(new String[0]), "empty selection");
        check(!RowPolicy.allowed(new String[]{qq}), "single app");
        check(!RowPolicy.allowed(new String[]{qq, music, classical, "com.aspiro.tidal"}), "four apps");
        check(!RowPolicy.allowed(new String[]{qq, null}), "missing package");
        check(!RowPolicy.allowed(new String[]{"", music}), "empty package");
        check(!RowPolicy.allowed(new String[]{qq, "  "}), "blank package");
        check(!RowPolicy.allowed(new String[]{qq, new String(qq)}), "equal package strings");
        check(!RowPolicy.allowed(new String[]{qq, music, qq}), "nonadjacent duplicate");
        check(!RowPolicy.allowed(new String[]{qq, music, music}), "duplicate at end");

        String token = "notice-a";
        for (int count = 2; count <= RowPolicy.LIMIT; count++) {
            for (int index = 0; index < count; index++) {
                check(RowPolicy.accepts(token, new String(token), count, index), "valid slot");
            }
            check(!RowPolicy.accepts(token, token, count, -1), "missing index");
            check(!RowPolicy.accepts(token, token, count, count), "past last slot");
        }
        check(!RowPolicy.accepts(token, token, 1, 0), "too few slots");
        check(!RowPolicy.accepts(token, token, 4, 0), "too many slots");
        check(!RowPolicy.accepts(null, null, 2, 0), "no token");
        check(!RowPolicy.accepts(null, token, 2, 0), "cleared token");
        check(!RowPolicy.accepts(token, null, 2, 0), "missing tap token");
        check(!RowPolicy.accepts("", "", 2, 0), "empty tokens");
        check(!RowPolicy.accepts("  ", "  ", 2, 0), "blank tokens");
        check(!RowPolicy.accepts(token, "notice-b", 3, 1), "stale tap");
        check(!RowPolicy.accepts(token, "NOTICE-A", 3, 1), "case mismatch");

        check(RowPolicy.caption(0, "QQ音乐").equals("1 QQ音乐"), "first caption");
        check(RowPolicy.caption(1, "Apple Music").equals("2 Apple Music"), "second caption");
        check(RowPolicy.caption(2, "Apple Music Classical").equals("3 Apple Music Classical"),
                "third caption");
        System.out.println("Notification row policy tests passed");
    }
}
