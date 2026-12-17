// SPDX-License-Identifier: MIT
package org.m8tcommunity.quick;

/** Selection and tap checks shared by the notification row and the offline tests. */
final class RowPolicy {
    static final int LIMIT = 3;

    private RowPolicy() {}

    private static boolean validSize(int count) {
        return count >= 2 && count <= LIMIT;
    }

    static boolean allowed(String[] packages) {
        if (packages == null || !validSize(packages.length)) return false;
        for (int i = 0; i < packages.length; i++) {
            String name = packages[i];
            if (name == null || name.isEmpty() || !name.equals(name.trim())) return false;
            for (int j = 0; j < i; j++) {
                if (name.equals(packages[j])) return false;
            }
        }
        return true;
    }

    static boolean accepts(String expected, String provided, int count, int index) {
        return expected != null && !expected.trim().isEmpty() && expected.equals(provided)
                && validSize(count) && index >= 0 && index < count;
    }

    // Keep the slot number visible even when System UI truncates a long app name.
    static String caption(int index, String label) {
        return (index + 1) + " " + label;
    }
}
