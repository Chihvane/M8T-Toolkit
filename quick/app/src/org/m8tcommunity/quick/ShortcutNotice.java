// SPDX-License-Identifier: MIT
package org.m8tcommunity.quick;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.service.notification.StatusBarNotification;
import android.content.SharedPreferences;
import android.view.View;
import android.widget.RemoteViews;
import java.util.List;
import java.util.UUID;

/** One local notification. No foreground service, boot receiver, timer or wake lock. */
final class ShortcutNotice {
    private ShortcutNotice(){}
    static final int LIST=1, DIRECT=2, ROW=3;
    static final String SLOT="slot";
    private static final int BASE=10;
    private static final int[] BUTTONS={R.id.first,R.id.second,R.id.third};
    static SharedPreferences row(Context c){
        return c.getSharedPreferences("row",Context.MODE_PRIVATE);
    }
    private static final String CHANNEL="switch", TOKEN="token";

    static Intent panel(Context c){
        return new Intent(c,PanelActivity.class).setAction(Intent.ACTION_MAIN)
                .addCategory(Intent.CATEGORY_LAUNCHER).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
    }
    private static Intent route(Context c){
        return new Intent(c,DirectActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
    }
    static int active(Context c){
        for(StatusBarNotification item:c.getSystemService(NotificationManager.class).getActiveNotifications()){
            if(item.getId()==DIRECT||item.getId()==LIST||item.getId()==ROW)return item.getId();
        }
        return 0;
    }
    static boolean valid(Context c,Intent request){
        NotificationManager nm=c.getSystemService(NotificationManager.class);
        if(request==null||!nm.areNotificationsEnabled())return false;
        NotificationChannel channel=nm.getNotificationChannel(CHANNEL);
        if(channel==null||channel.getImportance()==NotificationManager.IMPORTANCE_NONE)return false;
        String provided=request.getStringExtra(TOKEN);
        if(request.hasExtra(SLOT)){
            SharedPreferences p=row(c);
            return active(c)==ROW && RowPolicy.accepts(p.getString(TOKEN,null),provided,
                    p.getInt("count",0),request.getIntExtra(SLOT,-1));
        }
        String expected=DirectActivity.prefs(c).getString(TOKEN,null);
        return expected!=null && expected.equals(provided) && active(c)==DIRECT;
    }
    static void hide(Context c){
        DirectActivity.prefs(c).edit().remove(TOKEN).apply();
        row(c).edit().clear().apply();
        cancel(c,LIST,panel(c));
        cancel(c,DIRECT,route(c));
        for(int i=0;i<RowPolicy.LIMIT;i++)cancel(c,BASE+i,route(c));
        NotificationManager nm=c.getSystemService(NotificationManager.class);
        nm.cancel(DIRECT);
        nm.cancel(LIST);
        nm.cancel(ROW);
    }
    private static void cancel(Context c,int code,Intent intent){
        PendingIntent old=PendingIntent.getActivity(c,code,intent,
                PendingIntent.FLAG_NO_CREATE|PendingIntent.FLAG_IMMUTABLE);
        if(old!=null)old.cancel();
    }
    static boolean show(Context c,int mode){
        return show(c,mode,null);
    }
    static boolean show(Context c,int mode,List<Catalog.Entry> entries){
        boolean direct=mode==DIRECT;
        if(!direct&&mode!=LIST&&mode!=ROW)return false;
        if((mode==ROW)!=(entries!=null))return false;
        NotificationManager nm=c.getSystemService(NotificationManager.class);
        if(!nm.areNotificationsEnabled())return false;
        NotificationChannel channel=new NotificationChannel(CHANNEL,c.getString(R.string.channel),
                NotificationManager.IMPORTANCE_LOW);
        channel.setSound(null,null);
        channel.enableVibration(false);
        channel.setShowBadge(false);
        nm.createNotificationChannel(channel);
        NotificationChannel saved=nm.getNotificationChannel(CHANNEL);
        if(saved==null||saved.getImportance()==NotificationManager.IMPORTANCE_NONE)return false;
        if(direct&&DirectActivity.target(c)==null)return false;
        // Validate the whole selection before retiring the current notification.
        long[] first=new long[RowPolicy.LIMIT];
        if(entries!=null){
            String[] packages=new String[entries.size()];
            for(int i=0;i<entries.size();i++)packages[i]=entries.get(i).pkg;
            if(!RowPolicy.allowed(packages))return false;
            for(int i=0;i<entries.size();i++){
                Catalog.Entry e=entries.get(i);
                first[i]=DirectActivity.installed(c,e.component);
                if(first[i]<=0||Catalog.checkedIntent(c,e.component,e.uid)==null)return false;
            }
        }
        hide(c);
        int flags=PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_CANCEL_CURRENT;
        PendingIntent list=PendingIntent.getActivity(c,LIST,panel(c),flags);
        Notification.Builder b=new Notification.Builder(c,CHANNEL)
            .setSmallIcon(direct?R.drawable.jump:R.drawable.tiles)
            .setContentTitle(c.getString(direct?R.string.direct:R.string.panel))
            .setContentText(c.getString(direct?R.string.open_direct:R.string.open_list))
            .setOngoing(true).setShowWhen(false).setLocalOnly(true).setOnlyAlertOnce(true)
            .setVisibility(Notification.VISIBILITY_SECRET);
        if(direct){
            String token=UUID.randomUUID().toString();
            DirectActivity.prefs(c).edit().putString(TOKEN,token).apply();
            b.setContentIntent(PendingIntent.getActivity(c,DIRECT,route(c).putExtra(TOKEN,token),flags));
            b.addAction(new Notification.Action.Builder((android.graphics.drawable.Icon)null,
                c.getString(R.string.panel),list).setAuthenticationRequired(true).build());
        }else b.setContentIntent(list);
        if(entries!=null){
            String token=UUID.randomUUID().toString();
            SharedPreferences.Editor save=row(c).edit().clear().putString(TOKEN,token)
                    .putInt("count",entries.size());
            RemoteViews views=new RemoteViews(c.getPackageName(),R.layout.shortcuts);
            for(int i=0;i<entries.size();i++){
                Catalog.Entry e=entries.get(i);
                String key=i+".";
                save.putString(key+"entry",e.component.flattenToString())
                        .putInt(key+"uid",e.uid).putLong(key+"first",first[i]);
                int id=BUTTONS[i];
                String caption=RowPolicy.caption(i,e.label);
                views.setViewVisibility(id,View.VISIBLE);
                views.setTextViewText(id,caption);
                views.setContentDescription(id,caption);
                Intent intent=route(c).putExtra(TOKEN,token).putExtra(SLOT,i);
                views.setOnClickPendingIntent(id,PendingIntent.getActivity(c,BASE+i,intent,flags));
            }
            save.apply();
            b.setContentTitle(c.getString(R.string.row)).setContentText(c.getString(R.string.open_row))
                    .setStyle(new Notification.DecoratedCustomViewStyle())
                    .setCustomContentView(views).setCustomBigContentView(views);
        }
        try{
            nm.notify(mode,b.build());
        }catch(RuntimeException unavailable){
            hide(c);
            return false;
        }
        return true;
    }
}
