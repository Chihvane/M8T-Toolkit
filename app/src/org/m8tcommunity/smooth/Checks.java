package org.m8tcommunity.smooth;

/** Values in the UI must never suggest success for an inaccessible setting. */
final class Checks {
    static boolean matches(String model, String product, int sdk, String display) {
        return "Shanling M8T".equals(model) && "Shanling_M8T".equals(product)
            && sdk == 33 && "1.76".equals(display);
    }
    static String version(String value) {
        return value != null && value.matches("[0-9]+(\\.[0-9]+){0,5}") && value.length() <= 24
            ? value : "?";
    }
    static String scale(String value) {
        if (value == null || !value.matches("([0-9](\\.[0-9]{1,8})?|10(\\.0{1,8})?)")) return "?";
        if (!value.contains(".")) return value;
        while (value.endsWith("0")) value = value.substring(0, value.length() - 1);
        return value.endsWith(".") ? value.substring(0, value.length() - 1) : value;
    }
    static int disabled(String[] values) {
        int n = 0;
        for (String s : values) if ("0".equals(scale(s))) n++;
        return n;
    }
    static boolean canNote(String[] values) {
        if (values.length != 3) return false;
        for (String s : values) if ("?".equals(scale(s))) return false;
        return true;
    }
    private Checks() {}
}
