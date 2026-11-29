package com.antigravity.devlock;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.provider.Settings;

public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        try {
            Settings.Global.putInt(context.getContentResolver(), "development_settings_enabled", 1);
            Settings.Global.putInt(context.getContentResolver(), "adb_enabled", 1);
            Settings.Global.putString(context.getContentResolver(), "private_dns_mode", "hostname");
            Settings.Global.putString(context.getContentResolver(), "private_dns_specifier", "dns.adguard-dns.com");
        } catch (Exception ignored) {
        }
    }
}
