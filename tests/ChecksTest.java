package org.m8tcommunity.smooth;

public final class ChecksTest {
    public static void main(String[] args) {
        assert Checks.matches("Shanling M8T","Shanling_M8T",33,"1.76");
        assert !Checks.matches("Shanling M8","Shanling_M8T",33,"1.76");
        assert !Checks.matches("Shanling M8T","M8T",33,"1.76");
        assert !Checks.matches("Shanling M8T","Shanling_M8T",34,"1.76");
        assert !Checks.matches("Shanling M8T","Shanling_M8T",33,"1.77");
        assert Checks.version("21.0.7.3").equals("21.0.7.3");
        assert Checks.version("unexpected").equals("?");
        assert Checks.version(null).equals("?");
        for(String v:new String[]{null,"","null","NaN","1x","-1","2.3.4","10.01","0\n1"}) {
            assert Checks.scale(v).equals("?");
            assert !Checks.canNote(new String[]{"0",v,"0"});
        }
        assert Checks.disabled(new String[]{"0","0.0","?"})==2;
        assert Checks.canNote(new String[]{"1","0.5","0.0"});
        assert Checks.scale("0.5000").equals("0.5");
        assert Checks.scale("10.000").equals("10");
        System.out.println("Device, version and animation checks passed.");
    }
}
