// SPDX-License-Identifier: MIT
package org.m8tcommunity.quick;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.service.notification.StatusBarNotification;
import java.util.UUID;

/** One local notification. No foreground service, boot receiver, timer or wake lock. */
final class ShortcutNotice {
    private ShortcutNotice(){}
    static final int LIST=1, DIRECT=2;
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
            if(item.getId()==DIRECT||item.getId()==LIST)return item.getId();
        }
        return 0;
    }
    static boolean valid(Context c,Intent request){
        String expected=DirectActivity.prefs(c).getString(TOKEN,null);
        return expected!=null && request!=null && expected.equals(request.getStringExtra(TOKEN))
                && c.getSystemService(NotificationManager.class).areNotificationsEnabled()
                && active(c)==DIRECT;
    }
    static void hide(Context c){
        DirectActivity.prefs(c).edit().remove(TOKEN).apply();
        PendingIntent old=PendingIntent.getActivity(c,DIRECT,route(c),
                PendingIntent.FLAG_NO_CREATE|PendingIntent.FLAG_IMMUTABLE);
        if(old!=null)old.cancel();
        NotificationManager nm=c.getSystemService(NotificationManager.class);
        nm.cancel(DIRECT);
        nm.cancel(LIST);
    }
    static boolean show(Context c,int mode){
        boolean direct=mode==DIRECT;
        if(!direct&&mode!=LIST)return false;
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
        nm.notify(mode,b.build());
        return true;
    }
}
