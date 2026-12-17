// SPDX-License-Identifier: MIT
package org.m8tcommunity.quick;

import android.app.Activity;
import android.app.KeyguardManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.os.PowerManager;
import android.widget.Toast;

/** Private entry. Only the selected local component can be opened. */
public final class DirectActivity extends Activity {
    static SharedPreferences prefs(Context c){return c.getSharedPreferences("direct",MODE_PRIVATE);}
    static long installed(Context c,ComponentName name){
        if(name==null)return 0;
        try{
            return c.getPackageManager().getPackageInfo(name.getPackageName(),0).firstInstallTime;
        }catch(android.content.pm.PackageManager.NameNotFoundException | RuntimeException ex){
            return 0;
        }
    }
    static boolean select(Context c,Catalog.Entry e){
        long first=e==null?0:installed(c,e.component);
        if(e!=null&&(first<=0||Catalog.checkedIntent(c,e.component,e.uid)==null))return false;
        if(ShortcutNotice.active(c)==ShortcutNotice.DIRECT)ShortcutNotice.hide(c);
        SharedPreferences.Editor write=prefs(c).edit().clear();
        if(e!=null)write.putString("entry",e.component.flattenToString())
                .putString("label",e.label).putInt("uid",e.uid).putLong("first",first);
        write.apply();
        return true;
    }
    static String label(Context c){return prefs(c).getString("label",c.getString(R.string.choose));}
    static Intent target(Context c){
        return target(c,prefs(c),"");
    }
    private static Intent target(Context c,SharedPreferences p,String key){
        ComponentName name=ComponentName.unflattenFromString(p.getString(key+"entry",""));
        Intent target=Catalog.checkedIntent(c,name,p.getInt(key+"uid",-1));
        long first=p.getLong(key+"first",-1);
        return first>0 && first==installed(c,name)?target:null;
    }
    @Override protected void onCreate(Bundle state){
        super.onCreate(state);
        try{
            if(state!=null || getSystemService(KeyguardManager.class).isKeyguardLocked()
                    || !getSystemService(PowerManager.class).isInteractive())return;
            if(!ShortcutNotice.valid(this,getIntent()))return;
            int slot=getIntent().getIntExtra(ShortcutNotice.SLOT,-1);
            Intent target=slot<0?target(this):target(this,ShortcutNotice.row(this),slot+".");
            if(target==null){
                if(slot<0)select(this,null);
                else ShortcutNotice.hide(this);
                Toast.makeText(this,R.string.stale,Toast.LENGTH_LONG).show();
                startActivity(ShortcutNotice.panel(this));
            }else{
                startActivity(target);
            }
        }catch(RuntimeException ex){
            Toast.makeText(this,R.string.failed,Toast.LENGTH_SHORT).show();
        }finally{
            finish();
        }
    }
}
