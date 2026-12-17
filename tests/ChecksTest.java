package org.m8tcommunity.smooth;

public final class ChecksTest {
    public static void main(String[] args) throws java.io.IOException {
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
        final String model="Shanling M8T", name="Shanling_M8T";
        assert Firmware.device(model,name,33,"1.76")==Firmware.Device.SAME;
        assert Firmware.device(model,name,33,"1.75")==Firmware.Device.OLDER;
        assert Firmware.device(model,name,33,"1.77")==Firmware.Device.NEWER;
        assert Firmware.device(model,name,33,"2.00")==Firmware.Device.NEWER;
        assert Firmware.device(model,name,33,"1.76b")==Firmware.Device.OTHER;
        assert Firmware.device("M8",name,33,"1.76")==Firmware.Device.OTHER;
        assert Firmware.device(model,name,34,"1.76")==Firmware.Device.OTHER;
        byte[] sample={80,75,3,4};
        assert Firmware.compare(new java.io.ByteArrayInputStream(sample),4,n->true)==Firmware.WRONG_SIZE;
        assert Firmware.compare(new java.io.ByteArrayInputStream(sample),-1,n->true)==Firmware.WRONG_SIZE;
        assert Firmware.compare(new java.io.ByteArrayInputStream(sample),-1,n->false)==Firmware.CANCELLED;
        if(args.length==1) {
            java.io.File file=new java.io.File(args[0]);
            try(java.io.InputStream in=new java.io.FileInputStream(file)) {
                if(Firmware.compare(in,file.length(),n->true)!=Firmware.MATCH)
                    throw new AssertionError("Local reference mismatch");
            }
            try(java.io.InputStream in=new java.io.FilterInputStream(new java.io.FileInputStream(file)){
                boolean changed;
                @Override public int read(byte[] b,int offset,int length) throws java.io.IOException {
                    int n=super.read(b,offset,length);
                    if(!changed && n>0) { b[offset]^=1; changed=true; }
                    return n;
                }
            }) {
                if(Firmware.compare(in,file.length(),n->true)!=Firmware.WRONG_HASH)
                    throw new AssertionError("Altered stream accepted");
            }
            System.out.println("Local reference matched and single-bit change rejected.");
        }
        System.out.println("Device, version, firmware and animation checks passed.");
    }
}
