package com.antigravity.devlock;

public class AuthState {
    private static long authExpireTime = 0;
    private static long coolDownUntil = 0;
    private static final long AUTH_DURATION_MS = 180000; // 3 minutes

    public static synchronized void setAuthenticated(boolean auth) {
        if (auth) {
            authExpireTime = System.currentTimeMillis() + AUTH_DURATION_MS;
        } else {
            authExpireTime = 0;
        }
    }

    public static synchronized boolean isAuthenticated() {
        return System.currentTimeMillis() < authExpireTime;
    }

    public static synchronized void clear() {
        authExpireTime = 0;
    }

    public static synchronized void setCoolDown(long durationMs) {
        coolDownUntil = System.currentTimeMillis() + durationMs;
    }

    public static synchronized boolean isCoolDown() {
        return System.currentTimeMillis() < coolDownUntil;
    }
}
