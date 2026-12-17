package org.m8tcommunity.smooth;

import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/** Local comparison with one archived international download. No ZIP parsing. */
final class Firmware {
    static final long BYTES = 1269452465L;
    static final String SHA256 = "035008eab39666a3c26843aee2fa1dc339ec9df5d9246a89d6a6525f81f53df2";
    static final int IDLE=0, RUNNING=1, MATCH=2, WRONG_SIZE=3, WRONG_HASH=4, ERROR=5, CANCELLED=6;
    enum Device { OLDER, SAME, NEWER, OTHER }

    static Device device(String model, String name, int api, String version) {
        if (!"Shanling M8T".equals(model) || !"Shanling_M8T".equals(name) || api!=33 ||
                version==null || !version.matches("[1-9][0-9]?\\.[0-9]{2}")) return Device.OTHER;
        int code=Integer.parseInt(version.replace(".",""));
        if (code==176) return Device.SAME;
        return code<176 ? Device.OLDER : Device.NEWER;
    }

    interface Progress { boolean update(int percent); }

    static int compare(InputStream stream, long size, Progress progress) throws IOException {
        if (size >= 0 && size != BYTES) return WRONG_SIZE;
        MessageDigest md;
        try { md = MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IOException(e); }
        byte[] buffer = new byte[256*1024];
        long count=0;
        int previous=-1;
        while (true) {
            int per=(int)Math.min(99L,100L*count/BYTES);
            if (Thread.currentThread().isInterrupted()) return CANCELLED;
            if (previous!=per && !progress.update(per)) return CANCELLED;
            previous=per;
            int read=stream.read(buffer,0,(int)Math.min(buffer.length,BYTES+1-count));
            if (read<0) break;
            if (read==0) throw new IOException("Empty read");
            count+=read;
            if (count>BYTES) return WRONG_SIZE;
            md.update(buffer,0,read);
        }
        if (count!=BYTES) return WRONG_SIZE;
        StringBuilder hash=new StringBuilder();
        for(byte b:md.digest()) hash.append(Integer.toHexString((b&255)+256).substring(1));
        return SHA256.contentEquals(hash) ? MATCH : WRONG_HASH;
    }
    private Firmware() {}
}
