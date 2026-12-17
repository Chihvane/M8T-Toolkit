// SPDX-License-Identifier: MIT
package org.m8tcommunity.quick;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.content.res.ColorStateList;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.*;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class PanelActivity extends Activity {
    private static final int FG=0xfff2f4f4, SOFT=0xffa7b6be, GOLD=0xffebc183, PANEL=0xff19262e;
    private static final int MATCH=-1, WRAP=-2, LIMIT=8;
    private static final String KEY="pinned";
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private LinearLayout body;
    private ScrollView scroll;
    private List<Catalog.Entry> apps=Collections.emptyList();
    private boolean zh, dirty=true, visible, running;
    private int columns;
    private final BroadcastReceiver receiver=new BroadcastReceiver(){
        @Override public void onReceive(Context context,Intent intent) {
            dirty=true;
            refresh();
        }
    };
    private int dp(float n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private String s(String a,String b){return zh?a:b;}
    private void pad(View v,int x,int y){v.setPadding(dp(x),dp(y),dp(x),dp(y));}
    private LinearLayout box(boolean horizontal) {
        LinearLayout v=new LinearLayout(this);
        v.setOrientation(horizontal?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);
        if(horizontal)v.setGravity(Gravity.CENTER_VERTICAL);
        return v;
    }
    private GradientDrawable shape(int color,int round) {
        GradientDrawable d=new GradientDrawable();
        d.setColor(color);
        d.setCornerRadius(dp(round));
        return d;
    }
    private void press(View v,int color) {
        v.setBackground(new RippleDrawable(ColorStateList.valueOf(0x38f9dcad),
            shape(color,14),shape(0xffffffff,14)));
    }
    private TextView text(String value,int size,int color,boolean medium) {
        TextView t=new TextView(this);
        t.setText(value);
        t.setTextSize(size);
        t.setTextColor(color);
        if(medium)t.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        t.setGravity(Gravity.CENTER_VERTICAL);
        t.setIncludeFontPadding(false);
        return t;
    }
    private void link(LinearLayout row,String label,View.OnClickListener click) {
        TextView v=text(label,13,GOLD,true);
        press(v,PANEL);
        pad(v,13,8);
        v.setMinHeight(dp(48));
        v.setGravity(Gravity.CENTER);
        v.setOnClickListener(click);
        row.addView(v,WRAP,WRAP);
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        zh=Locale.getDefault().getLanguage().equals("zh");
        int width=getResources().getConfiguration().screenWidthDp;
        columns=width<340?3:(width<520?4:6);
        LinearLayout root=box(false),bar=box(true);
        pad(bar,16,9);
        TextView brand=text("M8T",24,FG,true);
        brand.setLetterSpacing(.05f);
        bar.addView(brand,new LinearLayout.LayoutParams(0,WRAP,1));
        link(bar,s("通知栏","Shortcuts"),v->options());
        ImageButton settings=new ImageButton(this);
        settings.setContentDescription(s("系统设置","System settings"));
        settings.setImageResource(R.drawable.gear);
        press(settings,0x00000000);
        settings.setOnClickListener(v->startSystem(new Intent(Settings.ACTION_SETTINGS)));
        bar.addView(settings,dp(48),dp(48));
        root.addView(bar,MATCH,WRAP);
        scroll=new ScrollView(this);
        scroll.setVerticalScrollBarEnabled(false);
        scroll.setOverScrollMode(View.OVER_SCROLL_IF_CONTENT_SCROLLS);
        body=box(false);
        body.setPadding(dp(10),dp(2),dp(10),dp(20));
        TextView wait=text(s("正在读取应用…","Loading apps…"),15,SOFT,false);
        pad(wait,10,20);
        body.addView(wait);
        scroll.addView(body,MATCH,WRAP);
        root.addView(scroll,new LinearLayout.LayoutParams(MATCH,0,1));
        setContentView(root);
        IntentFilter changes=new IntentFilter();
        changes.addAction(Intent.ACTION_PACKAGE_ADDED);
        changes.addAction(Intent.ACTION_PACKAGE_REMOVED);
        changes.addAction(Intent.ACTION_PACKAGE_CHANGED);
        changes.addDataScheme("package");
        registerReceiver(receiver,changes,Context.RECEIVER_NOT_EXPORTED);
        IntentFilter volume=new IntentFilter();
        volume.addAction(Intent.ACTION_EXTERNAL_APPLICATIONS_AVAILABLE);
        volume.addAction(Intent.ACTION_EXTERNAL_APPLICATIONS_UNAVAILABLE);
        volume.addAction(Intent.ACTION_PACKAGES_SUSPENDED);
        volume.addAction(Intent.ACTION_PACKAGES_UNSUSPENDED);
        registerReceiver(receiver,volume,Context.RECEIVER_NOT_EXPORTED);
    }
    @Override protected void onStart(){ super.onStart();visible=true;refresh(); }
    @Override protected void onStop(){ visible=false;super.onStop(); }
    @Override protected void onDestroy(){
        unregisterReceiver(receiver);
        worker.shutdownNow();
        super.onDestroy();
    }
    private void refresh(){
        if(!visible||running||!dirty)return;
        dirty=false;
        running=true;
        worker.execute(()->{
            List<Catalog.Entry> next=Catalog.load(getApplicationContext());
            runOnUiThread(()->{
                if(isDestroyed()||isFinishing())return;
                running=false;
                if(!visible){dirty=true;return;}
                if(dirty){refresh();return;}
                apps=next;
                fill();
            });
        });
    }
    private String id(Catalog.Entry e){return e.component.flattenToString();}
    private List<Catalog.Entry> pins(){
        String saved=getPreferences(MODE_PRIVATE).getString(KEY,null);
        List<Catalog.Entry> set=new ArrayList<>();
        if(saved==null) {
            for(Catalog.Entry e:apps) if(e.player && set.size()<4)set.add(e);
        } else {
            for(String name:saved.split("\n")) {
                for(Catalog.Entry e:apps) if(set.size()<LIMIT && id(e).equals(name) && !set.contains(e))set.add(e);
            }
        }
        return set;
    }
    private void toggle(Catalog.Entry e){
        if(!apps.contains(e)) {dirty=true;refresh();return;}
        List<Catalog.Entry> set=pins();
        if(!set.remove(e)){
            if(set.size()==LIMIT) {
                toast(s("最多固定 8 个，请先取消一个。","Unpin one of the eight favorites first."));
                return;
            }
            set.add(0,e);
        }
        List<String> ids=new ArrayList<>();
        for(Catalog.Entry app:set)ids.add(id(app));
        getPreferences(MODE_PRIVATE).edit().putString(KEY,TextUtils.join("\n",ids)).apply();
        fill();
        scroll.scrollTo(0,0);
    }
    private void fill(){
        body.removeAllViews();
        if(apps.isEmpty()){
            TextView t=text(s("未读取到应用，请检查系统设置。",
                "No launchable apps found. Open Settings or try again."),15,FG,false);
            pad(t,10,20);body.addView(t);
            link(body,s("重新读取","Reload"),v->{dirty=true;refresh();});
            return;
        }
        List<Catalog.Entry> pinned=pins();
        if(!pinned.isEmpty()){
            LinearLayout shelf=box(false);
            shelf.setBackground(shape(PANEL,22));
            shelf.setPadding(0,0,0,dp(5));
            body.addView(shelf,MATCH,WRAP);
            heading(shelf,s("常用","Favorites"),true);
            grid(shelf,pinned,true);
        }
        List<Catalog.Entry> others=new ArrayList<>(apps);
        others.removeAll(pinned);
        if(!others.isEmpty()){
            heading(body,pinned.isEmpty()?s("应用","Apps"):s("其他应用","More apps"),pinned.isEmpty());
            grid(body,others,false);
        }
    }
    private void heading(LinearLayout parent,String title,boolean guide){
        LinearLayout row=box(true);
        row.setPadding(dp(12),dp(12),dp(12),dp(6));
        row.addView(text(title,15,guide?GOLD:SOFT,true),new LinearLayout.LayoutParams(0,WRAP,1));
        if(guide)row.addView(text(s("长按设置直达或常用","Hold for shortcuts"),12,SOFT,false));
        parent.addView(row,MATCH,WRAP);
    }
    private void grid(LinearLayout parent,List<Catalog.Entry> entries,boolean pinned){
        for(int i=0;i<entries.size();i+=columns){
            LinearLayout row=box(true);
            row.setGravity(Gravity.TOP);
            row.setBaselineAligned(false);
            for(int j=i;j<i+columns;j++){
                View child=j<entries.size()?tile(entries.get(j),pinned):new Space(this);
                row.addView(child,new LinearLayout.LayoutParams(0,WRAP,1));
            }
            parent.addView(row,MATCH,WRAP);
        }
    }
    private View tile(Catalog.Entry e,boolean pinned){
        LinearLayout tile=box(false);
        tile.setGravity(Gravity.CENTER_HORIZONTAL);
        press(tile,0x00000000);
        tile.setPadding(dp(2),dp(8),dp(2),dp(8));
        tile.setContentDescription(e.label);
        ImageView icon=new ImageView(this);
        icon.setImageDrawable(e.icon);
        tile.addView(icon,dp(46),dp(46));
        TextView name=text(e.label,12,FG,false);
        name.setPadding(0,dp(5),0,0);
        name.setMaxLines(2);
        name.setMinLines(2);
        name.setEllipsize(TextUtils.TruncateAt.END);
        name.setGravity(Gravity.TOP|Gravity.CENTER_HORIZONTAL);
        name.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        tile.addView(name,MATCH,WRAP);
        tile.setOnClickListener(v->{
            if(!Catalog.open(this,e)){
                toast(s("暂时无法打开，正在刷新。","Couldn’t open this app. Refreshing."));
                dirty=true;refresh();
            }
        });
        tile.setOnLongClickListener(v->{
            String action=pinned?s("取消常用","Unpin"):s("添加到常用","Pin to favorites");
            new AlertDialog.Builder(this).setTitle(e.label).setItems(
                new String[]{s("设为直达","Set as direct target"),action,s("应用信息","App info")},(dialog,index)->{
                    if(index==0)choose(e);
                    else if(index==1)toggle(e);
                    else startSystem(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                        Uri.fromParts("package",e.pkg,null)));
                }).show();
            return true;
        });
        return tile;
    }
    private void toast(String message){Toast.makeText(this,message,Toast.LENGTH_LONG).show();}
    private void startSystem(Intent i){
        try{
            startActivity(i.setPackage("com.android.settings").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        }catch(RuntimeException missing){
            toast(s("请从系统下拉菜单打开设置。","Open Settings from the notification shade."));
        }
    }
    private void choose(Catalog.Entry entry){
        new AlertDialog.Builder(this).setTitle(s("设为直达","Set as direct target"))
            .setMessage(entry.label+"\n"+entry.pkg+"\n\n"+s(
             "解锁并点击「M8T 直达」时打开这个应用。音乐软件可能自动续播。可在「通知栏」中清除。",
             "After unlocking, tap M8T direct to open this app. Music apps can resume playback. Manage this choice in Shortcuts."))
            .setPositiveButton(s("确认选择","Use this app"),(dialog,index)->{
                if(!apps.contains(entry)){toast(s("请重新选择","Please select again"));return;}
                if(!DirectActivity.select(this,entry)){toast(s("请重新选择","Please select again"));return;}
                toast(s("已选择，请在通知栏菜单开启直达","Selected. Enable in Shortcuts"));
            }).setNegativeButton(android.R.string.cancel,null).show();
    }
    private void request(int mode){
        if(checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)
                ==android.content.pm.PackageManager.PERMISSION_GRANTED){
            showEntry(mode);
        }else{
            requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},mode);
        }
    }
    @Override public void onRequestPermissionsResult(int code,String[] names,int[] values){
        super.onRequestPermissionsResult(code,names,values);
        if(code!=ShortcutNotice.DIRECT && code!=ShortcutNotice.LIST && code!=ShortcutNotice.ROW)return;
        if(values.length==1 && values[0]==android.content.pm.PackageManager.PERMISSION_GRANTED){
            showEntry(code);
        }else{
            toast(s("未开启。仍可从快切图标使用列表。","Off. You can still open the app list from the icon."));
        }
    }
    private void pickRow(){
        if(dirty||running||apps.size()<2){
            toast(s("请稍候重试，需要至少两个应用。","Wait for two or more apps to load."));
            return;
        }
        List<Catalog.Entry> choices=pins();
        for(Catalog.Entry app:apps)if(!choices.contains(app))choices.add(app);
        String[] labels=new String[choices.size()];
        for(int i=0;i<choices.size();i++){
            Catalog.Entry e=choices.get(i);
            labels[i]=e.label+"\n"+e.pkg;
        }
        List<Catalog.Entry> selected=new ArrayList<>();
        AlertDialog picker=new AlertDialog.Builder(this)
            .setTitle(s("按顺序选 2 或 3 个应用","Choose 2 or 3 apps in order"))
            .setMultiChoiceItems(labels,null,(dialog,i,checked)->{
                AlertDialog d=(AlertDialog)dialog;
                Catalog.Entry entry=choices.get(i);
                if(checked){
                    boolean duplicate=false;
                    for(Catalog.Entry e:selected)if(entry.pkg.equals(e.pkg))duplicate=true;
                    if(duplicate||selected.size()==RowPolicy.LIMIT){
                        d.getListView().setItemChecked(i,false);
                        toast(s("最多选 3 个不同的应用。","Choose up to 3 different apps."));
                        return;
                    }
                    selected.add(entry);
                }else selected.remove(entry);
                d.getButton(AlertDialog.BUTTON_POSITIVE).setEnabled(selected.size()>=2);
            }).setNegativeButton(android.R.string.cancel,null)
            .setPositiveButton(s("下一步","Next"),(d,i)->confirmRow(selected)).show();
        picker.getButton(AlertDialog.BUTTON_POSITIVE).setEnabled(false);
    }
    private void confirmRow(List<Catalog.Entry> selected){
        StringBuilder message=new StringBuilder();
        for(int i=0;i<selected.size();i++){
            Catalog.Entry e=selected.get(i);
            message.append(RowPolicy.caption(i,e.label)).append("\n").append(e.pkg).append("\n\n");
        }
        message.append(s("解锁后的通知会显示应用名。获准读取通知的应用也可能看到。点按后音乐可能续播。开启会替换原快切通知。",
            "App names appear in the unlocked shade and may be visible to notification readers. Audio may resume on tap. This replaces the current Quick notification."));
        new AlertDialog.Builder(this).setTitle(s("多应用直达","App shortcuts"))
            .setMessage(message).setNegativeButton(android.R.string.cancel,null)
            .setPositiveButton(s("显示这组入口","Show shortcuts"),(d,i)->{
                if(!dirty&&!running&&apps.containsAll(selected)){
                    try{
                        if(ShortcutNotice.show(this,ShortcutNotice.ROW,selected)){
                            toast(s("已发送，请下拉查看。","Sent. Swipe down to check."));
                            return;
                        }
                    }catch(RuntimeException ignored){}
                }
                toast(s("请检查通知权限并重新选择应用。","Check notification access and select the apps again."));
            }).show();
    }
    private void showEntry(int mode){
        if(mode==ShortcutNotice.ROW){pickRow();return;}
        if(mode==ShortcutNotice.DIRECT && DirectActivity.target(this)==null){
            toast(getString(R.string.stale));return;
        }
        try{
            if(ShortcutNotice.show(this,mode)){
                toast(s("已发送，请下拉查看。","Sent. Swipe down to check."));return;
            }
        }catch(RuntimeException ignored){}
        toast(s("请检查快切的通知权限和通知类别。","Check notification permission and channel settings."));
    }
    private void options(){
        LinearLayout panel=box(false);
        pad(panel,20,8);
        String current=DirectActivity.label(this);
        int active=ShortcutNotice.active(this);
        String state=active==0?s("未开启","Off"):getString(active==ShortcutNotice.ROW?R.string.row:
                active==ShortcutNotice.DIRECT?R.string.direct:R.string.panel);
        TextView help=text(s("只显示一条静音通知。长按图标选择直达目标。点按直达通知可能自动续播，换目标后需重新开启。",
            "One silent notification. Hold an icon to choose a target. Direct may resume audio. Re-enable after changing the target."),14,SOFT,false);
        help.setPadding(0,0,0,dp(12));
        panel.addView(help);
        TextView status=text(s("当前  ·  ","Now  ·  ")+state+"\n"+s("直达  ·  ","Direct  ·  ")+current,15,FG,true);
        status.setPadding(0,0,0,dp(14));panel.addView(status);
        AlertDialog d=new AlertDialog.Builder(this).setTitle(s("通知栏快切","Notification shortcut"))
             .setNegativeButton(android.R.string.cancel,null).create();
        link(panel,s("多应用直达 · 选 2–3 个","Choose 2–3 apps"),v->{d.dismiss();request(ShortcutNotice.ROW);});
        panel.addView(new Space(this),1,dp(8));
        link(panel,s("显示应用列表入口","Show app list shortcut"),v->{d.dismiss();request(ShortcutNotice.LIST);});
        if(DirectActivity.prefs(this).contains("entry")){
            panel.addView(new Space(this),1,dp(8));
            link(panel,s("显示直达入口","Show direct shortcut"),v->{d.dismiss();request(ShortcutNotice.DIRECT);});
        }
        if(active!=0){
            panel.addView(new Space(this),1,dp(8));
            link(panel,s("关闭快切通知","Hide notification"),v->{ShortcutNotice.hide(this);d.dismiss();});
        }
        if(DirectActivity.prefs(this).contains("entry")){
            panel.addView(new Space(this),1,dp(8));
            link(panel,s("清除直达目标","Clear direct target"),v->{DirectActivity.select(this,null);d.dismiss();});
        }
        ScrollView wrap=new ScrollView(this);
        wrap.addView(panel);
        d.setView(wrap);
        d.show();
    }
}
