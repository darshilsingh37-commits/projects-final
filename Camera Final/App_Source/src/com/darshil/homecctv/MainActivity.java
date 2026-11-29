package com.darshil.homecctv;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.PowerManager;
import android.provider.Settings;
import android.widget.Button;
import android.widget.TextView;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.List;

public class MainActivity extends Activity {
    private static final int REQ_PERMS = 101;
    private TextView tvStatus;
    private TextView tvUrl;
    private Button btnToggle;
    private Button btnWan;
    private android.widget.EditText etSyncCode;
    private android.content.SharedPreferences prefs;
    private final android.os.Handler uiHandler = new android.os.Handler(android.os.Looper.getMainLooper());
    private final Runnable uiPoller = new Runnable() {
        @Override
        public void run() {
            refreshUi();
            uiHandler.postDelayed(this, 1000);
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        tvStatus = findViewById(R.id.tvStatus);
        tvUrl = findViewById(R.id.tvUrl);
        btnToggle = findViewById(R.id.btnToggle);
        btnWan = findViewById(R.id.btnWan);
        etSyncCode = findViewById(R.id.etSyncCode);
        prefs = getSharedPreferences("cctv_prefs", MODE_PRIVATE);
        String savedCode = prefs.getString("sync_code", "226462darshil");
        if (savedCode.trim().isEmpty()) savedCode = "226462darshil";
        etSyncCode.setText(savedCode);
        Button btnSwitchCam = findViewById(R.id.btnSwitchCam);
        Button btnTorch = findViewById(R.id.btnTorch);
        Button btnBattery = findViewById(R.id.btnBattery);

        btnToggle.setOnClickListener(v -> {
            if (CctvService.isRunning) {
                Intent stop = new Intent(this, CctvService.class);
                stop.setAction(CctvService.ACTION_STOP);
                startService(stop);
                btnToggle.postDelayed(this::refreshUi, 300);
            } else {
                if (ensurePermissions()) {
                    startCctvService();
                }
            }
        });

        btnSwitchCam.setOnClickListener(v -> {
            if (CctvService.isRunning) {
                Intent i = new Intent(this, CctvService.class);
                i.setAction(CctvService.ACTION_SWITCH_CAM);
                startService(i);
            } else {
                Toast.makeText(this, "Start the CCTV server first", Toast.LENGTH_SHORT).show();
            }
        });

        btnTorch.setOnClickListener(v -> {
            if (CctvService.isRunning) {
                Intent i = new Intent(this, CctvService.class);
                i.setAction(CctvService.ACTION_TOGGLE_TORCH);
                startService(i);
            } else {
                Toast.makeText(this, "Start the CCTV server first", Toast.LENGTH_SHORT).show();
            }
        });

        btnWan.setOnClickListener(v -> {
            if (CctvService.isRunning) {
                Intent i = new Intent(this, CctvService.class);
                i.setAction(CctvService.ACTION_TOGGLE_WAN);
                startService(i);
                btnWan.postDelayed(this::refreshUi, 300);
            } else {
                Toast.makeText(this, "Start the CCTV server first", Toast.LENGTH_SHORT).show();
            }
        });

        btnBattery.setOnClickListener(v -> {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                PowerManager pm = (PowerManager) getSystemService(POWER_SERVICE);
                if (pm != null && !pm.isIgnoringBatteryOptimizations(getPackageName())) {
                    Intent i = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS);
                    i.setData(Uri.parse("package:" + getPackageName()));
                    startActivity(i);
                } else {
                    Toast.makeText(this, "Battery optimization already disabled!", Toast.LENGTH_SHORT).show();
                }
            }
        });
    }

    @Override
    protected void onResume() {
        super.onResume();
        refreshUi();
        uiHandler.postDelayed(uiPoller, 1000);
    }

    @Override
    protected void onPause() {
        uiHandler.removeCallbacks(uiPoller);
        super.onPause();
    }

    private void refreshUi() {
        if (CctvService.isRunning) {
            tvStatus.setText("STATUS: LIVE STREAMING (PIN: " + CctvService.currentPin + ")");
            tvStatus.setTextColor(Color.parseColor("#4ADE80"));
            StringBuilder info = new StringBuilder();
            info.append("Same Wi-Fi:\n").append(CctvService.getLocalIpUrls()).append("/?pin=").append(CctvService.currentPin);
            if (CctvService.wanUrl != null) {
                info.append("\n\nRemote / Different Wi-Fi:\n").append(CctvService.wanUrl).append("/?pin=").append(CctvService.currentPin);
                info.append("\nTunnel Password (if asked once): ").append(CctvService.wanUnlockIp);
                btnWan.setText("DISABLE REMOTE / WAN LINK");
            } else if (CctvService.wanConnecting) {
                info.append("\n\nRemote / WAN: Connecting tunnel...");
                btnWan.setText("CONNECTING WAN...");
            } else if (CctvService.wanError != null) {
                info.append("\n\nRemote / WAN Error: ").append(CctvService.wanError);
                btnWan.setText("RETRY REMOTE / WAN LINK");
            } else {
                btnWan.setText("ENABLE REMOTE / WAN LINK (Different Wi-Fi)");
            }
            tvUrl.setText(info.toString());
            btnToggle.setText("STOP CCTV SERVER");
        } else {
            tvStatus.setText("STATUS: STOPPED");
            tvStatus.setTextColor(Color.parseColor("#F87171"));
            tvUrl.setText("Stream URL will appear here when started");
            btnToggle.setText("START CCTV SERVER");
            btnWan.setText("ENABLE REMOTE / WAN LINK (Different Wi-Fi)");
        }
    }

    private boolean ensurePermissions() {
        List<String> needed = new ArrayList<>();
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            needed.add(Manifest.permission.CAMERA);
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            needed.add(Manifest.permission.RECORD_AUDIO);
        }
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            needed.add(Manifest.permission.POST_NOTIFICATIONS);
        }
        if (!needed.isEmpty()) {
            requestPermissions(needed.toArray(new String[0]), REQ_PERMS);
            return false;
        }
        return true;
    }

    private void startCctvService() {
        String code = etSyncCode.getText().toString().trim();
        if (code.isEmpty()) code = "226462darshil";
        etSyncCode.setText(code);
        prefs.edit().putString("sync_code", code).apply();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            PowerManager pm = (PowerManager) getSystemService(POWER_SERVICE);
            if (pm != null && !pm.isIgnoringBatteryOptimizations(getPackageName())) {
                try {
                    Intent b = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS);
                    b.setData(Uri.parse("package:" + getPackageName()));
                    startActivity(b);
                } catch (Exception ignored) {}
            }
        }
        Intent i = new Intent(this, CctvService.class);
        i.setAction(CctvService.ACTION_START);
        i.putExtra("sync_code", code);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            startForegroundService(i);
        } else {
            startService(i);
        }
        btnToggle.postDelayed(this::refreshUi, 400);
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_PERMS) {
            if (checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED &&
                    checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                startCctvService();
            } else {
                Toast.makeText(this, "Camera & Microphone permissions are required for CCTV.", Toast.LENGTH_LONG).show();
            }
        }
    }
}
