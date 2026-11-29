package com.antigravity.devlock;

import android.accessibilityservice.AccessibilityService;
import android.content.Intent;
import android.database.ContentObserver;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import java.util.List;

public class DevLockAccessibilityService extends AccessibilityService {
    private static DevLockAccessibilityService instance;
    private ContentObserver securityObserver;
    private Handler watchdogHandler = new Handler(Looper.getMainLooper());

    private final Runnable watchdogRunnable = new Runnable() {
        @Override
        public void run() {
            if (!AuthState.isAuthenticated()) {
                enforceSecuritySettings();
            }
            watchdogHandler.postDelayed(this, 2500);
        }
    };

    public static DevLockAccessibilityService getInstance() {
        return instance;
    }

    @Override
    public void onCreate() {
        super.onCreate();
        instance = this;
        enforceSecuritySettings();
        registerSecurityObserver();
        watchdogHandler.postDelayed(watchdogRunnable, 2500);
    }

    @Override
    protected void onServiceConnected() {
        super.onServiceConnected();
        instance = this;
        enforceSecuritySettings();
    }

    @Override
    public void onDestroy() {
        super.onDestroy();
        instance = null;
        watchdogHandler.removeCallbacks(watchdogRunnable);
        if (securityObserver != null) {
            try {
                getContentResolver().unregisterContentObserver(securityObserver);
            } catch (Exception ignored) {
            }
        }
    }

    public void enforceSecuritySettings() {
        try {
            // 1. Force ADB Debugging to stay Enabled
            Settings.Global.putInt(getContentResolver(), "development_settings_enabled", 1);
            Settings.Global.putInt(getContentResolver(), "adb_enabled", 1);

            // 2. Force Ad-Blocking Private DNS to stay Enabled
            Settings.Global.putString(getContentResolver(), "private_dns_mode", "hostname");
            Settings.Global.putString(getContentResolver(), "private_dns_specifier", "dns.adguard-dns.com");
        } catch (Exception ignored) {
        }
    }

    private void registerSecurityObserver() {
        try {
            securityObserver = new ContentObserver(new Handler(Looper.getMainLooper())) {
                @Override
                public void onChange(boolean selfChange) {
                    super.onChange(selfChange);
                    if (!AuthState.isAuthenticated()) {
                        enforceSecuritySettings();
                    }
                }
            };
            getContentResolver().registerContentObserver(
                Settings.Global.getUriFor("adb_enabled"),
                false,
                securityObserver
            );
            getContentResolver().registerContentObserver(
                Settings.Global.getUriFor("development_settings_enabled"),
                false,
                securityObserver
            );
            getContentResolver().registerContentObserver(
                Settings.Global.getUriFor("private_dns_mode"),
                false,
                securityObserver
            );
            getContentResolver().registerContentObserver(
                Settings.Global.getUriFor("private_dns_specifier"),
                false,
                securityObserver
            );
        } catch (Exception ignored) {
        }
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
        if (event == null) return;

        CharSequence pkg = event.getPackageName();
        if (pkg == null) return;
        String pkgName = pkg.toString();

        // If the user leaves settings, invalidate active authentication session
        if (!pkgName.equals("com.android.tv.settings") && !pkgName.equals("com.antigravity.devlock")) {
            AuthState.clear();
            return;
        }

        if (pkgName.equals("com.antigravity.devlock")) {
            return;
        }

        if (AuthState.isAuthenticated()) {
            return;
        }

        if (AuthState.isCoolDown()) {
            return;
        }

        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null) return;

        try {
            String lockedTitle = getRestrictedSectionTitle(root, event);
            if (lockedTitle != null) {
                launchAuthScreen(lockedTitle);
            }
        } finally {
            root.recycle();
        }
    }

    private String getRestrictedSectionTitle(AccessibilityNodeInfo root, AccessibilityEvent event) {
        // 1. Inspect decor_title in Android TV settings
        List<AccessibilityNodeInfo> decorTitles = root.findAccessibilityNodeInfosByViewId("com.android.tv.settings:id/decor_title");
        if (decorTitles != null && !decorTitles.isEmpty()) {
            for (AccessibilityNodeInfo node : decorTitles) {
                CharSequence text = node.getText();
                if (text != null) {
                    String str = text.toString().toLowerCase();
                    if (str.contains("developer")) {
                        return "DEVELOPER OPTIONS LOCKED";
                    }
                    if (str.contains("private dns")) {
                        return "PRIVATE DNS LOCKED";
                    }
                }
            }
        }

        // 2. Check for unique Developer Options content
        if (!root.findAccessibilityNodeInfosByText("USB debugging").isEmpty()) {
            return "DEVELOPER OPTIONS LOCKED";
        }
        if (!root.findAccessibilityNodeInfosByText("Enable developer options").isEmpty()) {
            return "DEVELOPER OPTIONS LOCKED";
        }
        if (!root.findAccessibilityNodeInfosByText("Take bug report").isEmpty()) {
            return "DEVELOPER OPTIONS LOCKED";
        }

        // 3. Check for Private DNS dialog or radio options
        if (!root.findAccessibilityNodeInfosByText("Private DNS provider hostname").isEmpty()) {
            return "PRIVATE DNS LOCKED";
        }
        if (!root.findAccessibilityNodeInfosByText("Enter hostname of DNS provider").isEmpty()) {
            return "PRIVATE DNS LOCKED";
        }
        if (!root.findAccessibilityNodeInfosByText("dns.adguard-dns.com").isEmpty()) {
            return "PRIVATE DNS LOCKED";
        }

        // 4. Check event class name for direct Development activity
        CharSequence className = event.getClassName();
        if (className != null) {
            String cls = className.toString();
            if (cls.contains("DevelopmentActivity") || cls.contains("DevelopmentSettings")) {
                return "DEVELOPER OPTIONS LOCKED";
            }
        }

        return null;
    }

    public void launchAuthScreen(String title) {
        Intent intent = new Intent(this, AuthActivity.class);
        intent.putExtra("title", title);
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_NO_ANIMATION);
        startActivity(intent);
    }

    @Override
    public void onInterrupt() {
    }
}
