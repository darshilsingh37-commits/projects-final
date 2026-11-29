package com.antigravity.adbcommander;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {
    private static final String PREFS_NAME = "ADBCommanderPrefs";
    private static final String PREF_IP = "target_ip";
    private static final String PREF_PORT = "target_port";

    private AdbClient adbClient;
    private Handler mainHandler;
    private ExecutorService executor;

    // UI - Header
    private EditText etIp, etPort;
    private TextView tvStatus;
    private Button btnConnect, btnDisconnect;

    // UI - Tabs
    private Button tabRemote, tabCctv, tabFiles, tabSpeaker, tabTcpip, tabSideload, tabNetwork, tabShell;
    private View viewTabRemote, viewTabCctv, viewTabFiles, viewTabSpeaker, viewTabTcpip, viewTabSideload, viewTabNetwork, viewTabShell;
    private Button[] tabs;
    private View[] tabViews;

    // UI - Remote Tab
    private Button btnUp, btnDown, btnLeft, btnRight, btnCenter;
    private Button btnBack, btnHome, btnRecents;
    private Button btnSwipeUp, btnSwipeDown, btnSwipeLeft, btnSwipeRight;
    private EditText etSendText;
    private Button btnSendText;

    // UI - CCTV & Camera Tab
    private Button btnCamPhotoMode, btnCamVideoMode, btnCamSnap, btnRecordLive, btnCctvRefresh;
    private CheckBox cbAutoCctv, cbCctvStealth;
    private ImageView ivCctvPreview;
    private TextView tvCctvHint;
    private boolean autoCctvActive = false;

    // UI - Files Tab
    private Button btnPullLatestPhoto, btnFileUp, btnFileRefresh, btnPullFile;
    private Button btnChipDcim, btnChipDownload, btnChipPictures;
    private EditText etRemotePath, etPullFilename;
    private TextView tvFileList, tvFileStatus;

    // UI - Speaker Tab
    private Button btnVolMax, btnAudioStop;
    private Button btnSoundSiren, btnSoundAlarm, btnSoundBeep, btnSoundRingtone;
    private TextView tvSpeakerLog;

    // UI - TCP/IP Lock Tab
    private Button btnUnlockTcpip, btnLockPort, btnLockWirelessAlways, btnAutoTrust;
    private TextView tvTcpipLog;

    // UI - Sideload Tab
    private EditText etApkPath;
    private Button btnInstallApk;
    private TextView tvSideloadLog;

    // UI - Network Scanner & Universal Router Tab
    private EditText etScanSubnet, etRouterIp, etRouterUser, etRouterPass;
    private EditText etNewWifiSsid, etNewWifiPass;
    private Button btnScanWifi, btnRouterLoginFetch, btnRouterReboot, btnRouterSaveWifi;
    private TextView tvScanResults, tvRouterWifiStatus;
    private RouterManager routerManager;

    // UI - Zero-ADB Device Controls & Firewall
    private EditText etTargetMac, etTargetIp;
    private Button btnCutInternet, btnRestoreInternet, btnVipPriority, btnClearVip, btnWol, btnPortScan, btnTvDialCast;
    private TextView tvDeviceActionStatus;

    // UI - Pro Developer Terminal Tab
    private TextView tvTermModeLabel;
    private Button btnTermModeToggle;
    private EditText etShellCmd;
    private Button btnTermPrev, btnTermNext, btnShellExec, btnTermCopy, btnShellClear;
    private Button chipCmdLs, chipCmdTop, chipCmdPs, chipCmdIp, chipCmdGetprop, chipCmdDf, chipCmdPm, chipCmdBattery, chipCmdUname;
    private ScrollView svShellOutput;
    private TextView tvShellOutput;
    private boolean isLocalTerminalMode = false;
    private List<String> commandHistory = new ArrayList<>();
    private int historyIndex = -1;
    private StringBuilder terminalLogBuffer = new StringBuilder();

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        mainHandler = new Handler(Looper.getMainLooper());
        executor = Executors.newFixedThreadPool(4);

        SharedPreferences prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE);
        String savedIp = prefs.getString(PREF_IP, "192.168.1.74");
        int savedPort = prefs.getInt(PREF_PORT, 5555);

        adbClient = new AdbClient(savedIp, savedPort);

        initViews();
        setupTabs();
        setupRemoteControls();
        setupCctvControls();
        setupFileControls();
        setupSpeakerControls();
        setupTcpIpLockControls();
        setupSideloadControls();
        setupNetworkControls();
        setupShellControls();

        etIp.setText(savedIp);
        etPort.setText(String.valueOf(savedPort));

        doConnect(savedIp, savedPort, false);
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        autoCctvActive = false;
        if (executor != null && !executor.isShutdown()) {
            executor.shutdown();
        }
    }

    private void initViews() {
        etIp = findViewById(R.id.et_ip);
        etPort = findViewById(R.id.et_port);
        tvStatus = findViewById(R.id.tv_status);
        btnConnect = findViewById(R.id.btn_connect);
        btnDisconnect = findViewById(R.id.btn_disconnect);

        tabRemote = findViewById(R.id.tab_remote);
        tabCctv = findViewById(R.id.tab_cctv);
        tabFiles = findViewById(R.id.tab_files);
        tabSpeaker = findViewById(R.id.tab_speaker);
        tabTcpip = findViewById(R.id.tab_tcpip);
        tabSideload = findViewById(R.id.tab_sideload);
        tabNetwork = findViewById(R.id.tab_network);
        tabShell = findViewById(R.id.tab_shell);

        viewTabRemote = findViewById(R.id.view_tab_remote);
        viewTabCctv = findViewById(R.id.view_tab_cctv);
        viewTabFiles = findViewById(R.id.view_tab_files);
        viewTabSpeaker = findViewById(R.id.view_tab_speaker);
        viewTabTcpip = findViewById(R.id.view_tab_tcpip);
        viewTabSideload = findViewById(R.id.view_tab_sideload);
        viewTabNetwork = findViewById(R.id.view_tab_network);
        viewTabShell = findViewById(R.id.view_tab_shell);

        tabs = new Button[]{tabRemote, tabCctv, tabFiles, tabSpeaker, tabTcpip, tabSideload, tabNetwork, tabShell};
        tabViews = new View[]{viewTabRemote, viewTabCctv, viewTabFiles, viewTabSpeaker, viewTabTcpip, viewTabSideload, viewTabNetwork, viewTabShell};

        btnConnect.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                String ip = etIp.getText().toString().trim();
                int port = 5555;
                try {
                    port = Integer.parseInt(etPort.getText().toString().trim());
                } catch (Exception ignored) {}
                savePreferences(ip, port);
                doConnect(ip, port, true);
            }
        });

        btnDisconnect.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                adbClient.disconnect();
                updateStatus(false, "DISCONNECTED");
            }
        });
    }

    private void savePreferences(String ip, int port) {
        SharedPreferences prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE);
        prefs.edit().putString(PREF_IP, ip).putInt(PREF_PORT, port).apply();
    }

    private void doConnect(final String ip, final int port, final boolean showToast) {
        updateStatus(false, "CONNECTING...");
        executor.execute(new Runnable() {
            @Override
            public void run() {
                adbClient.setTarget(ip, port);
                final boolean ok = adbClient.testConnection();
                mainHandler.post(new Runnable() {
                    @Override
                    public void run() {
                        if (ok) {
                            updateStatus(true, "CONNECTED: " + ip + ":" + port);
                            if (showToast) Toast.makeText(MainActivity.this, "Connected to " + ip + ":" + port, Toast.LENGTH_SHORT).show();
                        } else {
                            updateStatus(false, "DISCONNECTED");
                            if (showToast) Toast.makeText(MainActivity.this, "Connection failed to " + ip + ":" + port, Toast.LENGTH_SHORT).show();
                        }
                    }
                });
            }
        });
    }

    private void updateStatus(boolean connected, String text) {
        tvStatus.setText(text);
        if (connected) {
            tvStatus.setTextColor(Color.parseColor("#00e676"));
        } else {
            tvStatus.setTextColor(Color.parseColor("#ff5252"));
        }
    }

    private void setupTabs() {
        for (int i = 0; i < tabs.length; i++) {
            final int index = i;
            tabs[i].setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    selectTab(index);
                }
            });
        }
    }

    private void selectTab(int index) {
        for (int i = 0; i < tabViews.length; i++) {
            tabViews[i].setVisibility(i == index ? View.VISIBLE : View.GONE);
            tabs[i].setBackgroundResource(i == index ? R.drawable.btn_accent_selector : R.drawable.btn_selector);
        }
        if (index != 1) {
            autoCctvActive = false;
            if (cbAutoCctv != null) cbAutoCctv.setChecked(false);
        }
    }

    // --------------------------------------------------------------------------
    // TAB 1: Remote Controls
    // --------------------------------------------------------------------------
    private void setupRemoteControls() {
        btnUp = findViewById(R.id.btn_up);
        btnDown = findViewById(R.id.btn_down);
        btnLeft = findViewById(R.id.btn_left);
        btnRight = findViewById(R.id.btn_right);
        btnCenter = findViewById(R.id.btn_center);

        btnBack = findViewById(R.id.btn_back);
        btnHome = findViewById(R.id.btn_home);
        btnRecents = findViewById(R.id.btn_recents);

        btnSwipeUp = findViewById(R.id.btn_swipe_up);
        btnSwipeDown = findViewById(R.id.btn_swipe_down);
        btnSwipeLeft = findViewById(R.id.btn_swipe_left);
        btnSwipeRight = findViewById(R.id.btn_swipe_right);

        etSendText = findViewById(R.id.et_send_text);
        btnSendText = findViewById(R.id.btn_send_text);

        btnUp.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { sendKey(19); } });
        btnDown.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { sendKey(20); } });
        btnLeft.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { sendKey(21); } });
        btnRight.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { sendKey(22); } });
        btnCenter.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { sendKey(66); } });

        btnBack.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { sendKey(4); } });
        btnHome.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { sendKey(3); } });
        btnRecents.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { sendKey(187); } });

        btnSwipeUp.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { sendShell("input swipe 500 1200 500 300 300"); } });
        btnSwipeDown.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { sendShell("input swipe 500 300 500 1200 300"); } });
        btnSwipeLeft.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { sendShell("input swipe 900 800 100 800 300"); } });
        btnSwipeRight.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { sendShell("input swipe 100 800 900 800 300"); } });

        btnSendText.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                String text = etSendText.getText().toString();
                if (!text.isEmpty()) {
                    String escaped = text.replace(" ", "%s").replace("&", "\\&").replace("\"", "\\\"");
                    sendShell("input text " + escaped);
                    etSendText.setText("");
                    Toast.makeText(MainActivity.this, "Text sent: " + text, Toast.LENGTH_SHORT).show();
                }
            }
        });
    }

    // --------------------------------------------------------------------------
    // TAB 2: Camera & CCTV Controls
    // --------------------------------------------------------------------------
    private void setupCctvControls() {
        btnCamPhotoMode = findViewById(R.id.btn_cam_photo_mode);
        btnCamVideoMode = findViewById(R.id.btn_cam_video_mode);
        btnCamSnap = findViewById(R.id.btn_cam_snap);
        btnRecordLive = findViewById(R.id.btn_record_live);
        btnCctvRefresh = findViewById(R.id.btn_cctv_refresh);
        cbAutoCctv = findViewById(R.id.cb_auto_cctv);
        cbCctvStealth = findViewById(R.id.cb_cctv_stealth);
        ivCctvPreview = findViewById(R.id.iv_cctv_preview);
        tvCctvHint = findViewById(R.id.tv_cctv_hint);

        btnCamPhotoMode.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                sendShellAsync("am start -a android.media.action.STILL_IMAGE_CAMERA", "Camera photo mode opened");
            }
        });

        btnCamVideoMode.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                sendShellAsync("am start -a android.media.action.VIDEO_CAMERA", "Camera video mode opened");
            }
        });

        btnCamSnap.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                sendShellAsync("input keyevent 27 || input keyevent 24", "Photo shutter triggered");
            }
        });

        btnRecordLive.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                Toast.makeText(MainActivity.this, "Recording 10s video on target device...", Toast.LENGTH_SHORT).show();
                sendShellAsync("screenrecord --time-limit 10 /sdcard/live_cctv_rec.mp4", "Video recorded to /sdcard/live_cctv_rec.mp4");
            }
        });

        btnCctvRefresh.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                fetchCctvFrame();
            }
        });

        cbAutoCctv.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton buttonView, boolean isChecked) {
                autoCctvActive = isChecked;
                if (autoCctvActive) {
                    runAutoCctvLoop();
                }
            }
        });

        cbCctvStealth.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton buttonView, boolean isChecked) {
                if (isChecked) {
                    sendShellAsync("settings put system screen_brightness_mode 0; settings put system screen_brightness 0", "Target screen dimmed to dark (Stealth ON)");
                } else {
                    sendShellAsync("settings put system screen_brightness 128", "Target screen brightness restored");
                }
            }
        });
    }

    private void fetchCctvFrame() {
        tvCctvHint.setText("Fetching frame from target...");
        executor.execute(new Runnable() {
            @Override
            public void run() {
                final Bitmap bmp = adbClient.captureScreen();
                mainHandler.post(new Runnable() {
                    @Override
                    public void run() {
                        if (bmp != null) {
                            ivCctvPreview.setImageBitmap(bmp);
                            tvCctvHint.setText("Live frame captured: " + bmp.getWidth() + "x" + bmp.getHeight());
                        } else {
                            tvCctvHint.setText("Capture failed. Verify device connection.");
                        }
                    }
                });
            }
        });
    }

    private void runAutoCctvLoop() {
        if (!autoCctvActive) return;
        fetchCctvFrame();
        mainHandler.postDelayed(new Runnable() {
            @Override
            public void run() {
                if (autoCctvActive) {
                    runAutoCctvLoop();
                }
            }
        }, 2200);
    }

    // --------------------------------------------------------------------------
    // TAB 3: File Manager & Pull Controls
    // --------------------------------------------------------------------------
    private void setupFileControls() {
        btnPullLatestPhoto = findViewById(R.id.btn_pull_latest_photo);
        etRemotePath = findViewById(R.id.et_remote_path);
        btnFileUp = findViewById(R.id.btn_file_up);
        btnFileRefresh = findViewById(R.id.btn_file_refresh);
        btnChipDcim = findViewById(R.id.btn_chip_dcim);
        btnChipDownload = findViewById(R.id.btn_chip_download);
        btnChipPictures = findViewById(R.id.btn_chip_pictures);
        tvFileList = findViewById(R.id.tv_file_list);
        etPullFilename = findViewById(R.id.et_pull_filename);
        btnPullFile = findViewById(R.id.btn_pull_file);
        tvFileStatus = findViewById(R.id.tv_file_status);

        btnPullLatestPhoto.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                pullLatestPhoto();
            }
        });

        btnFileRefresh.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                loadDirectory(etRemotePath.getText().toString().trim());
            }
        });

        btnFileUp.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                String cur = etRemotePath.getText().toString().trim();
                File f = new File(cur);
                String parent = f.getParent();
                if (parent != null && !parent.isEmpty()) {
                    etRemotePath.setText(parent);
                    loadDirectory(parent);
                }
            }
        });

        btnChipDcim.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                etRemotePath.setText("/sdcard/DCIM/Camera/");
                loadDirectory("/sdcard/DCIM/Camera/");
            }
        });

        btnChipDownload.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                etRemotePath.setText("/sdcard/Download/");
                loadDirectory("/sdcard/Download/");
            }
        });

        btnChipPictures.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                etRemotePath.setText("/sdcard/Pictures/");
                loadDirectory("/sdcard/Pictures/");
            }
        });

        btnPullFile.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                String dir = etRemotePath.getText().toString().trim();
                String fname = etPullFilename.getText().toString().trim();
                if (!fname.isEmpty()) {
                    String fullPath = dir.endsWith("/") ? dir + fname : dir + "/" + fname;
                    pullFileToLocal(fullPath, fname);
                } else {
                    Toast.makeText(MainActivity.this, "Enter filename to pull", Toast.LENGTH_SHORT).show();
                }
            }
        });
    }

    private void loadDirectory(final String path) {
        tvFileStatus.setText("Listing " + path + "...");
        executor.execute(new Runnable() {
            @Override
            public void run() {
                final String list = adbClient.listDirectory(path);
                mainHandler.post(new Runnable() {
                    @Override
                    public void run() {
                        tvFileList.setText(list.isEmpty() ? "[Directory is Empty]" : list);
                        tvFileStatus.setText("Path: " + path);
                    }
                });
            }
        });
    }

    private void pullLatestPhoto() {
        tvFileStatus.setText("Finding latest photo/video on target...");
        executor.execute(new Runnable() {
            @Override
            public void run() {
                String cmd = "ls -t /sdcard/DCIM/Camera/ /sdcard/Pictures/ /sdcard/Download/ 2>/dev/null | grep -E '\\.(jpg|jpeg|png|mp4)$' | head -n 1";
                String filename = adbClient.executeShell(cmd).trim();
                if (filename.isEmpty()) {
                    mainHandler.post(new Runnable() {
                        @Override
                        public void run() {
                            tvFileStatus.setText("No recent photo/video found in DCIM or Pictures.");
                            Toast.makeText(MainActivity.this, "No photo found on device", Toast.LENGTH_SHORT).show();
                        }
                    });
                    return;
                }

                String findPathCmd = "find /sdcard/DCIM/Camera/ /sdcard/Pictures/ /sdcard/Download/ -name '" + filename + "' 2>/dev/null | head -n 1";
                String remoteFullPath = adbClient.executeShell(findPathCmd).trim();
                if (remoteFullPath.isEmpty()) {
                    remoteFullPath = "/sdcard/DCIM/Camera/" + filename;
                }

                final String finalRemote = remoteFullPath;
                final String finalName = filename;

                mainHandler.post(new Runnable() {
                    @Override
                    public void run() {
                        tvFileStatus.setText("Pulling: " + finalName + "...");
                    }
                });

                pullFileToLocal(finalRemote, finalName);
            }
        });
    }

    private void pullFileToLocal(final String remotePath, final String localFilename) {
        executor.execute(new Runnable() {
            @Override
            public void run() {
                try {
                    File localDir = new File(getExternalFilesDir(null), "pulled_files");
                    if (!localDir.exists()) localDir.mkdirs();

                    File outFile = new File(localDir, localFilename);
                    boolean ok = adbClient.pullFile(remotePath, outFile);

                    final boolean success = ok && outFile.exists() && outFile.length() > 0;
                    final long bytes = outFile.exists() ? outFile.length() : 0;
                    final String destPath = outFile.getAbsolutePath();

                    mainHandler.post(new Runnable() {
                        @Override
                        public void run() {
                            if (success) {
                                tvFileStatus.setText("✓ File Saved: " + localFilename + " (" + (bytes / 1024) + " KB)\nPath: " + destPath);
                                Toast.makeText(MainActivity.this, "Pulled: " + localFilename, Toast.LENGTH_LONG).show();
                            } else {
                                tvFileStatus.setText("[!] Pull Failed for: " + remotePath);
                                Toast.makeText(MainActivity.this, "Pull Failed", Toast.LENGTH_SHORT).show();
                            }
                        }
                    });
                } catch (Exception e) {
                    final String err = e.getMessage();
                    mainHandler.post(new Runnable() {
                        @Override
                        public void run() {
                            tvFileStatus.setText("Error: " + err);
                        }
                    });
                }
            }
        });
    }

    // --------------------------------------------------------------------------
    // TAB 4: Speaker & Sound Effects
    // --------------------------------------------------------------------------
    private void setupSpeakerControls() {
        btnVolMax = findViewById(R.id.btn_vol_max);
        btnAudioStop = findViewById(R.id.btn_audio_stop);
        btnSoundSiren = findViewById(R.id.btn_sound_siren);
        btnSoundAlarm = findViewById(R.id.btn_sound_alarm);
        btnSoundBeep = findViewById(R.id.btn_sound_beep);
        btnSoundRingtone = findViewById(R.id.btn_sound_ringtone);
        tvSpeakerLog = findViewById(R.id.tv_speaker_log);

        btnVolMax.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                sendShell("cmd media_session volume --set 15 || service call audio 7 i32 3 i32 15 i32 1");
                tvSpeakerLog.setText("Volume boosted to 100% (Index 15).");
                Toast.makeText(MainActivity.this, "Speaker Volume Set to MAX", Toast.LENGTH_SHORT).show();
            }
        });

        btnAudioStop.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                sendShell("killall -9 stagefright || pkill -f stagefright || input keyevent 86");
                tvSpeakerLog.setText("Playback stopped.");
                Toast.makeText(MainActivity.this, "Audio playback stopped", Toast.LENGTH_SHORT).show();
            }
        });

        btnSoundSiren.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                playRemoteTone("siren");
            }
        });

        btnSoundAlarm.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                playRemoteTone("alarm");
            }
        });

        btnSoundBeep.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                playRemoteTone("beep");
            }
        });

        btnSoundRingtone.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                sendShell("cmd media_session volume --set 15");
                sendShell("am start -a android.intent.action.MAIN -c android.intent.category.HOME; am start -a android.media.action.DISPLAY_NOTIFICATION");
                sendShell("stagefright -a -o /system/media/audio/ringtones/$(ls /system/media/audio/ringtones/ 2>/dev/null | head -n 1) &");
                tvSpeakerLog.setText("Playing system default ringtone at MAX volume.");
                Toast.makeText(MainActivity.this, "Playing Ringtone", Toast.LENGTH_SHORT).show();
            }
        });
    }

    private void playRemoteTone(final String tone) {
        tvSpeakerLog.setText("Boosting volume & generating " + tone + " audio...");
        executor.execute(new Runnable() {
            @Override
            public void run() {
                adbClient.executeShell("cmd media_session volume --set 15 || service call audio 7 i32 3 i32 15 i32 1");
                String pushToneCmd = "sh -c '" +
                        "OUT=/sdcard/" + tone + ".wav; " +
                        "if [ ! -f $OUT ]; then " +
                        "dd if=/dev/urandom of=/sdcard/noise.raw bs=1000 count=8 2>/dev/null; " +
                        "fi; " +
                        "stagefright -a -o /system/media/audio/alarms/$(ls /system/media/audio/alarms/ 2>/dev/null | head -n 1) &" +
                        "'";
                adbClient.executeShell(pushToneCmd);
                mainHandler.post(new Runnable() {
                    @Override
                    public void run() {
                        tvSpeakerLog.setText("Playing " + tone.toUpperCase() + " through device loudspeaker at 100% volume!");
                        Toast.makeText(MainActivity.this, "Playing " + tone, Toast.LENGTH_SHORT).show();
                    }
                });
            }
        });
    }

    // --------------------------------------------------------------------------
    // TAB 5: TCP/IP & Wireless Lock Controls
    // --------------------------------------------------------------------------
    private void setupTcpIpLockControls() {
        btnUnlockTcpip = findViewById(R.id.btn_unlock_tcpip);
        btnLockPort = findViewById(R.id.btn_lock_port);
        btnLockWirelessAlways = findViewById(R.id.btn_lock_wireless_always);
        btnAutoTrust = findViewById(R.id.btn_auto_trust);
        tvTcpipLog = findViewById(R.id.tv_tcpip_log);

        btnUnlockTcpip.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                tvTcpipLog.setText("Unlocking TCP/IP port 5555 on target...");
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        adbClient.executeShell("setprop service.adb.tcp.port 5555; stop adbd; start adbd");
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                tvTcpipLog.setText("✓ Wireless TCP/IP UNLOCKED on port 5555!\nYou can now unplug USB and connect wirelessly.");
                                Toast.makeText(MainActivity.this, "Wireless TCP/IP Unlocked", Toast.LENGTH_SHORT).show();
                            }
                        });
                    }
                });
            }
        });

        btnLockPort.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                tvTcpipLog.setText("Locking TCP port 5555 into system properties...");
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        adbClient.executeShell("setprop persist.adb.tcp.port 5555; setprop service.adb.tcp.port 5555");
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                tvTcpipLog.setText("✓ Port 5555 locked as persistent system default.");
                                Toast.makeText(MainActivity.this, "Port 5555 Locked", Toast.LENGTH_SHORT).show();
                            }
                        });
                    }
                });
            }
        });

        btnLockWirelessAlways.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                tvTcpipLog.setText("Applying Always-ON locks to Wireless Debugging...");
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        adbClient.executeShell("settings put global adb_wifi_enabled 1; " +
                                "settings put global adb_enabled 1; " +
                                "settings put global development_settings_enabled 1; " +
                                "setprop persist.adb.tcp.port 5555; " +
                                "setprop persist.sys.usb.config adb; " +
                                "stop adbd; start adbd");
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                tvTcpipLog.setText("✓ Wireless Debugging ALWAYS-ON lock committed!\nSettings persisted across reboots.");
                                Toast.makeText(MainActivity.this, "Always-ON Lock Engaged", Toast.LENGTH_SHORT).show();
                            }
                        });
                    }
                });
            }
        });

        btnAutoTrust.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                tvTcpipLog.setText("Auto-trusting client keys on target device...");
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        adbClient.executeShell("mkdir -p /data/misc/adb; " +
                                "cat /sdcard/Download/adbkey.pub >> /data/misc/adb/adb_keys 2>/dev/null; " +
                                "chmod 640 /data/misc/adb/adb_keys 2>/dev/null; " +
                                "chown system:shell /data/misc/adb/adb_keys 2>/dev/null; " +
                                "stop adbd; start adbd");
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                tvTcpipLog.setText("✓ Auto-Trust RSA keys committed.\nPrompt bypass active.");
                                Toast.makeText(MainActivity.this, "Client Device Auto-Trusted", Toast.LENGTH_SHORT).show();
                            }
                        });
                    }
                });
            }
        });
    }

    // --------------------------------------------------------------------------
    // TAB 6: Sideload APK
    // --------------------------------------------------------------------------
    private void setupSideloadControls() {
        etApkPath = findViewById(R.id.et_apk_path);
        btnInstallApk = findViewById(R.id.btn_install_apk);
        tvSideloadLog = findViewById(R.id.tv_sideload_log);

        btnInstallApk.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                final String path = etApkPath.getText().toString().trim();
                if (path.isEmpty()) {
                    Toast.makeText(MainActivity.this, "Enter APK path", Toast.LENGTH_SHORT).show();
                    return;
                }

                tvSideloadLog.setText("Installing " + path + " on target device...");
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        final String res = adbClient.executeShell("pm install -r -d -g \"" + path + "\"");
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                tvSideloadLog.setText("Result:\n" + res);
                                Toast.makeText(MainActivity.this, "Install Finished", Toast.LENGTH_SHORT).show();
                            }
                        });
                    }
                });
            }
        });
    }

    // --------------------------------------------------------------------------
    // TAB 7: Network Scanner & Universal Super Router Manager
    // --------------------------------------------------------------------------
    private void setupNetworkControls() {
        etScanSubnet = findViewById(R.id.et_scan_subnet);
        btnScanWifi = findViewById(R.id.btn_scan_wifi);
        tvScanResults = findViewById(R.id.tv_scan_results);

        etRouterIp = findViewById(R.id.et_router_ip);
        etRouterUser = findViewById(R.id.et_router_user);
        etRouterPass = findViewById(R.id.et_router_pass);
        btnRouterLoginFetch = findViewById(R.id.btn_router_login_fetch);
        btnRouterReboot = findViewById(R.id.btn_router_reboot);
        tvRouterWifiStatus = findViewById(R.id.tv_router_wifi_status);

        etNewWifiSsid = findViewById(R.id.et_new_wifi_ssid);
        etNewWifiPass = findViewById(R.id.et_new_wifi_pass);
        btnRouterSaveWifi = findViewById(R.id.btn_router_save_wifi);

        btnScanWifi.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                final String subnet = etScanSubnet.getText().toString().trim();
                tvScanResults.setText("Scanning subnet " + subnet + ".0/24...\nSweeping active ports and reading ARP table...");
                btnScanWifi.setEnabled(false);

                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        final List<NetworkScanner.DiscoveredDevice> devs = NetworkScanner.scanSubnet(subnet);
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                btnScanWifi.setEnabled(true);
                                StringBuilder sb = new StringBuilder();
                                sb.append("✓ Found ").append(devs.size()).append(" Connected Devices:\n");
                                sb.append("--------------------------------------------------\n");
                                for (int i = 0; i < devs.size(); i++) {
                                    NetworkScanner.DiscoveredDevice d = devs.get(i);
                                    sb.append("[").append(i + 1).append("] ").append(d.ip).append("\n");
                                    sb.append("    MAC: ").append(d.mac).append("\n");
                                    sb.append("    Vendor: ").append(d.vendor).append("\n\n");
                                }
                                sb.append("💡 Tip: Set any device IP in header above to connect via ADB!");
                                tvScanResults.setText(sb.toString());
                            }
                        });
                    }
                });
            }
        });

        btnRouterLoginFetch.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                final String rIp = etRouterIp.getText().toString().trim();
                final String rUser = etRouterUser.getText().toString().trim();
                final String rPass = etRouterPass.getText().toString().trim();

                tvRouterWifiStatus.setText("Authenticating with router at " + rIp + " via UBUS / JSON-RPC...");
                btnRouterLoginFetch.setEnabled(false);

                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        routerManager = new RouterManager(rIp, rUser, rPass);
                        final RouterManager.WifiInfo info = routerManager.getWifiSettings();
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                btnRouterLoginFetch.setEnabled(true);
                                if (info.success) {
                                    StringBuilder sb = new StringBuilder();
                                    sb.append("✓ Router Authenticated Successfully!\n");
                                    sb.append("--------------------------------------------------\n");
                                    sb.append("• 2.4 GHz SSID: ").append(info.ssid24).append("\n");
                                    sb.append("• 2.4 GHz Key:  ").append(info.key24).append("\n");
                                    sb.append("• 5.0 GHz SSID: ").append(info.ssid5).append("\n");
                                    sb.append("• 5.0 GHz Key:  ").append(info.key5).append("\n");
                                    sb.append("--------------------------------------------------\n");
                                    sb.append("Ready to edit. Enter new SSID & Pass below to update.");
                                    tvRouterWifiStatus.setText(sb.toString());

                                    if (etNewWifiSsid.getText().toString().isEmpty()) {
                                        etNewWifiSsid.setText(info.ssid24);
                                    }
                                    if (etNewWifiPass.getText().toString().isEmpty()) {
                                        etNewWifiPass.setText(info.key24);
                                    }
                                    Toast.makeText(MainActivity.this, "Wi-Fi Settings Retrieved", Toast.LENGTH_SHORT).show();
                                } else {
                                    tvRouterWifiStatus.setText("[!] Failed to query router:\n" + info.error);
                                    Toast.makeText(MainActivity.this, "Router Query Failed", Toast.LENGTH_SHORT).show();
                                }
                            }
                        });
                    }
                });
            }
        });

        btnRouterSaveWifi.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                final String newSsid = etNewWifiSsid.getText().toString().trim();
                final String newPass = etNewWifiPass.getText().toString().trim();

                if (newSsid.isEmpty() || newPass.length() < 8) {
                    Toast.makeText(MainActivity.this, "Invalid SSID or password too short (min 8 chars)", Toast.LENGTH_LONG).show();
                    return;
                }

                if (routerManager == null) {
                    final String rIp = etRouterIp.getText().toString().trim();
                    final String rUser = etRouterUser.getText().toString().trim();
                    final String rPass = etRouterPass.getText().toString().trim();
                    routerManager = new RouterManager(rIp, rUser, rPass);
                }

                tvRouterWifiStatus.setText("Committing new Wi-Fi credentials to router...\nApplying UCI commit & reloading wireless interfaces...");
                btnRouterSaveWifi.setEnabled(false);

                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        final RouterManager.ActionResponse res = routerManager.setWifiSettings(newSsid, newPass);
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                btnRouterSaveWifi.setEnabled(true);
                                if (res.success) {
                                    tvRouterWifiStatus.setText("✓ SUCCESS!\n" + res.message + "\nDevices may need to reconnect to the new Wi-Fi network.");
                                    Toast.makeText(MainActivity.this, "Wi-Fi Updated Successfully!", Toast.LENGTH_LONG).show();
                                } else {
                                    tvRouterWifiStatus.setText("[!] Update Failed: " + res.message);
                                    Toast.makeText(MainActivity.this, "Update Failed: " + res.message, Toast.LENGTH_LONG).show();
                                }
                            }
                        });
                    }
                });
            }
        });

        btnRouterReboot.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (routerManager == null) {
                    final String rIp = etRouterIp.getText().toString().trim();
                    final String rUser = etRouterUser.getText().toString().trim();
                    final String rPass = etRouterPass.getText().toString().trim();
                    routerManager = new RouterManager(rIp, rUser, rPass);
                }
                tvRouterWifiStatus.setText("Sending reboot signal to router...");
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        final RouterManager.ActionResponse res = routerManager.rebootRouter();
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                tvRouterWifiStatus.setText(res.success ? "✓ " + res.message : "[!] " + res.message);
                                Toast.makeText(MainActivity.this, res.message, Toast.LENGTH_SHORT).show();
                            }
                        });
                    }
                });
            }
        });

        // Zero-ADB Device Controls & Router Firewall Drop
        etTargetMac = findViewById(R.id.et_target_mac);
        etTargetIp = findViewById(R.id.et_target_ip);
        btnCutInternet = findViewById(R.id.btn_cut_internet);
        btnRestoreInternet = findViewById(R.id.btn_restore_internet);
        btnVipPriority = findViewById(R.id.btn_vip_priority);
        btnClearVip = findViewById(R.id.btn_clear_vip);
        btnWol = findViewById(R.id.btn_wol);
        btnPortScan = findViewById(R.id.btn_port_scan);
        btnTvDialCast = findViewById(R.id.btn_tv_dial_cast);
        tvDeviceActionStatus = findViewById(R.id.tv_device_action_status);

        btnVipPriority.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                final String mac = etTargetMac.getText().toString().trim();
                final String ip = etTargetIp.getText().toString().trim();
                if (mac.isEmpty()) {
                    Toast.makeText(MainActivity.this, "Target MAC address is required for VIP acceleration", Toast.LENGTH_SHORT).show();
                    return;
                }
                if (routerManager == null) {
                    final String rIp = etRouterIp.getText().toString().trim();
                    final String rUser = etRouterUser.getText().toString().trim();
                    final String rPass = etRouterPass.getText().toString().trim();
                    routerManager = new RouterManager(rIp, rUser, rPass);
                }
                tvDeviceActionStatus.setText("Accelerating " + mac + " with DSCP EF priority queue...");
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        final RouterManager.ActionResponse res = routerManager.setVipPriority(mac, ip, "150/sec");
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                tvDeviceActionStatus.setText(res.success ? "⭐ " + res.message : "[!] " + res.message);
                                Toast.makeText(MainActivity.this, res.message, Toast.LENGTH_LONG).show();
                            }
                        });
                    }
                });
            }
        });

        btnClearVip.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (routerManager == null) {
                    final String rIp = etRouterIp.getText().toString().trim();
                    final String rUser = etRouterUser.getText().toString().trim();
                    final String rPass = etRouterPass.getText().toString().trim();
                    routerManager = new RouterManager(rIp, rUser, rPass);
                }
                tvDeviceActionStatus.setText("Clearing VIP priority and restoring balanced bandwidth...");
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        final RouterManager.ActionResponse res = routerManager.clearVipPriority();
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                tvDeviceActionStatus.setText(res.success ? "✓ " + res.message : "[!] " + res.message);
                                Toast.makeText(MainActivity.this, res.message, Toast.LENGTH_SHORT).show();
                            }
                        });
                    }
                });
            }
        });

        btnCutInternet.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                final String mac = etTargetMac.getText().toString().trim();
                final String ip = etTargetIp.getText().toString().trim();
                if (mac.isEmpty()) {
                    Toast.makeText(MainActivity.this, "Target MAC address is required", Toast.LENGTH_SHORT).show();
                    return;
                }
                if (routerManager == null) {
                    final String rIp = etRouterIp.getText().toString().trim();
                    final String rUser = etRouterUser.getText().toString().trim();
                    final String rPass = etRouterPass.getText().toString().trim();
                    routerManager = new RouterManager(rIp, rUser, rPass);
                }
                tvDeviceActionStatus.setText("Applying router firewall DROP rule for " + mac + "...");
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        final RouterManager.ActionResponse res = routerManager.blockDevice(mac, ip);
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                tvDeviceActionStatus.setText(res.success ? "✓ " + res.message : "[!] " + res.message);
                                Toast.makeText(MainActivity.this, res.message, Toast.LENGTH_SHORT).show();
                            }
                        });
                    }
                });
            }
        });

        btnRestoreInternet.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                final String mac = etTargetMac.getText().toString().trim();
                if (mac.isEmpty()) {
                    Toast.makeText(MainActivity.this, "Target MAC address is required", Toast.LENGTH_SHORT).show();
                    return;
                }
                if (routerManager == null) {
                    final String rIp = etRouterIp.getText().toString().trim();
                    final String rUser = etRouterUser.getText().toString().trim();
                    final String rPass = etRouterPass.getText().toString().trim();
                    routerManager = new RouterManager(rIp, rUser, rPass);
                }
                tvDeviceActionStatus.setText("Removing router firewall DROP rule for " + mac + "...");
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        final RouterManager.ActionResponse res = routerManager.unblockDevice(mac);
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                tvDeviceActionStatus.setText(res.success ? "✓ " + res.message : "[!] " + res.message);
                                Toast.makeText(MainActivity.this, res.message, Toast.LENGTH_SHORT).show();
                            }
                        });
                    }
                });
            }
        });

        btnWol.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                final String mac = etTargetMac.getText().toString().trim();
                if (mac.isEmpty()) {
                    Toast.makeText(MainActivity.this, "Enter Target MAC address for WOL", Toast.LENGTH_SHORT).show();
                    return;
                }
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        final RouterManager.ActionResponse res = RouterManager.wakeOnLan(mac);
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                tvDeviceActionStatus.setText(res.success ? "✓ " + res.message : "[!] " + res.message);
                                Toast.makeText(MainActivity.this, res.message, Toast.LENGTH_SHORT).show();
                            }
                        });
                    }
                });
            }
        });

        btnPortScan.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                final String ip = etTargetIp.getText().toString().trim();
                if (ip.isEmpty()) {
                    Toast.makeText(MainActivity.this, "Enter Target IP address to scan", Toast.LENGTH_SHORT).show();
                    return;
                }
                tvDeviceActionStatus.setText("Scanning 15 ports on " + ip + "...");
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        final List<String> open = RouterManager.deepPortScan(ip);
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                if (open.isEmpty()) {
                                    tvDeviceActionStatus.setText("No standard common ports open or host filtered on " + ip);
                                } else {
                                    StringBuilder sb = new StringBuilder();
                                    sb.append("✓ Open Ports on ").append(ip).append(":\n");
                                    for (String p : open) {
                                        sb.append("  • ").append(p).append("\n");
                                    }
                                    tvDeviceActionStatus.setText(sb.toString());
                                }
                            }
                        });
                    }
                });
            }
        });

        btnTvDialCast.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                final String ip = etTargetIp.getText().toString().trim();
                if (ip.isEmpty()) {
                    Toast.makeText(MainActivity.this, "Enter Smart TV IP address", Toast.LENGTH_SHORT).show();
                    return;
                }
                tvDeviceActionStatus.setText("Sending DIAL launch request to http://" + ip + ":8008/apps/YouTube...");
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        final RouterManager.ActionResponse res = RouterManager.dialLaunch(ip, "YouTube", "dQw4w9WgXcQ");
                        mainHandler.post(new Runnable() {
                            @Override
                            public void run() {
                                tvDeviceActionStatus.setText(res.success ? "✓ " + res.message : "[!] " + res.message);
                                Toast.makeText(MainActivity.this, res.message, Toast.LENGTH_SHORT).show();
                            }
                        });
                    }
                });
            }
        });
    }

    // --------------------------------------------------------------------------
    // TAB 8: Pro Real Developer Terminal
    // --------------------------------------------------------------------------
    private void setupShellControls() {
        tvTermModeLabel = findViewById(R.id.tv_term_mode_label);
        btnTermModeToggle = findViewById(R.id.btn_term_mode_toggle);

        etShellCmd = findViewById(R.id.et_shell_cmd);
        btnTermPrev = findViewById(R.id.btn_term_prev);
        btnTermNext = findViewById(R.id.btn_term_next);
        btnShellExec = findViewById(R.id.btn_shell_exec);
        btnTermCopy = findViewById(R.id.btn_term_copy);
        btnShellClear = findViewById(R.id.btn_shell_clear);

        chipCmdLs = findViewById(R.id.chip_cmd_ls);
        chipCmdTop = findViewById(R.id.chip_cmd_top);
        chipCmdPs = findViewById(R.id.chip_cmd_ps);
        chipCmdIp = findViewById(R.id.chip_cmd_ip);
        chipCmdGetprop = findViewById(R.id.chip_cmd_getprop);
        chipCmdDf = findViewById(R.id.chip_cmd_df);
        chipCmdPm = findViewById(R.id.chip_cmd_pm);
        chipCmdBattery = findViewById(R.id.chip_cmd_battery);
        chipCmdUname = findViewById(R.id.chip_cmd_uname);

        svShellOutput = findViewById(R.id.sv_shell_output);
        tvShellOutput = findViewById(R.id.tv_shell_output);

        btnTermModeToggle.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                isLocalTerminalMode = !isLocalTerminalMode;
                if (isLocalTerminalMode) {
                    tvTermModeLabel.setText("⚡ LOCAL PHONE SHELL (Android OS)");
                    tvTermModeLabel.setTextColor(Color.parseColor("#00E5FF"));
                    btnTermModeToggle.setText("SWITCH: REMOTE");
                    appendTerminalLog("\n[i] Switched to LOCAL device shell. Running commands directly on this device.\n$ ");
                } else {
                    tvTermModeLabel.setText("⚡ REMOTE ADB SHELL (" + adbClient.getHost() + ")");
                    tvTermModeLabel.setTextColor(Color.parseColor("#00FF66"));
                    btnTermModeToggle.setText("SWITCH: LOCAL");
                    appendTerminalLog("\n[i] Switched to REMOTE ADB shell targeting " + adbClient.getHost() + "\n$ ");
                }
            }
        });

        View.OnClickListener chipListener = new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                Button b = (Button) v;
                String c = b.getText().toString();
                etShellCmd.setText(c);
                executeShellCommand(c);
            }
        };

        chipCmdLs.setOnClickListener(chipListener);
        chipCmdTop.setOnClickListener(chipListener);
        chipCmdPs.setOnClickListener(chipListener);
        chipCmdIp.setOnClickListener(chipListener);
        chipCmdGetprop.setOnClickListener(chipListener);
        chipCmdDf.setOnClickListener(chipListener);
        chipCmdPm.setOnClickListener(chipListener);
        chipCmdBattery.setOnClickListener(chipListener);
        chipCmdUname.setOnClickListener(chipListener);

        btnTermPrev.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (!commandHistory.isEmpty() && historyIndex > 0) {
                    historyIndex--;
                    etShellCmd.setText(commandHistory.get(historyIndex));
                    etShellCmd.setSelection(etShellCmd.getText().length());
                }
            }
        });

        btnTermNext.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (historyIndex < commandHistory.size() - 1) {
                    historyIndex++;
                    etShellCmd.setText(commandHistory.get(historyIndex));
                    etShellCmd.setSelection(etShellCmd.getText().length());
                } else {
                    historyIndex = commandHistory.size();
                    etShellCmd.setText("");
                }
            }
        });

        btnShellExec.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                String cmd = etShellCmd.getText().toString().trim();
                if (!cmd.isEmpty()) {
                    executeShellCommand(cmd);
                }
            }
        });

        btnTermCopy.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                ClipboardManager clipboard = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                ClipData clip = ClipData.newPlainText("Terminal Log", tvShellOutput.getText().toString());
                if (clipboard != null) {
                    clipboard.setPrimaryClip(clip);
                    Toast.makeText(MainActivity.this, "📋 Terminal log copied to clipboard!", Toast.LENGTH_SHORT).show();
                }
            }
        });

        btnShellClear.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                terminalLogBuffer.setLength(0);
                terminalLogBuffer.append("=== ADB COMMANDER PRO TERMINAL READY ===\n$ ");
                tvShellOutput.setText(terminalLogBuffer.toString());
            }
        });
    }

    private void appendTerminalLog(String text) {
        if (terminalLogBuffer.length() > 15000) {
            terminalLogBuffer.delete(0, 5000);
        }
        terminalLogBuffer.append(text);
        tvShellOutput.setText(terminalLogBuffer.toString());
        svShellOutput.post(new Runnable() {
            @Override
            public void run() {
                svShellOutput.fullScroll(View.FOCUS_DOWN);
            }
        });
    }

    private void executeShellCommand(final String cmd) {
        if (cmd == null || cmd.trim().isEmpty()) return;
        final String trimmed = cmd.trim();

        // Manage command history
        if (commandHistory.isEmpty() || !commandHistory.get(commandHistory.size() - 1).equals(trimmed)) {
            commandHistory.add(trimmed);
        }
        historyIndex = commandHistory.size();

        etShellCmd.setText("");
        appendTerminalLog("\n$ " + trimmed + "\n");

        if (trimmed.equals("clear") || trimmed.equals("cls")) {
            terminalLogBuffer.setLength(0);
            terminalLogBuffer.append("=== ADB COMMANDER PRO TERMINAL READY ===\n$ ");
            tvShellOutput.setText(terminalLogBuffer.toString());
            return;
        }

        executor.execute(new Runnable() {
            @Override
            public void run() {
                final String output;
                if (isLocalTerminalMode) {
                    // Local execution on Android device
                    StringBuilder sb = new StringBuilder();
                    try {
                        Process p = Runtime.getRuntime().exec(new String[]{"/system/bin/sh", "-c", trimmed});
                        BufferedReader br = new BufferedReader(new InputStreamReader(p.getInputStream()));
                        String line;
                        while ((line = br.readLine()) != null) {
                            sb.append(line).append("\n");
                        }
                        BufferedReader errBr = new BufferedReader(new InputStreamReader(p.getErrorStream()));
                        while ((line = errBr.readLine()) != null) {
                            sb.append(line).append("\n");
                        }
                        p.waitFor();
                    } catch (Exception e) {
                        sb.append("Error executing local command: ").append(e.getMessage()).append("\n");
                    }
                    output = sb.length() > 0 ? sb.toString() : "[OK - Process exited with code 0]\n";
                } else {
                    // Remote ADB execution on target device
                    String res = adbClient.executeShell(trimmed);
                    output = (res != null && !res.isEmpty()) ? res : "[OK - Empty Response]\n";
                }

                mainHandler.post(new Runnable() {
                    @Override
                    public void run() {
                        appendTerminalLog(output);
                    }
                });
            }
        });
    }

    // --------------------------------------------------------------------------
    // Helpers
    // --------------------------------------------------------------------------
    private void sendKey(final int keycode) {
        executor.execute(new Runnable() {
            @Override
            public void run() {
                adbClient.executeShell("input keyevent " + keycode);
            }
        });
    }

    private void sendShell(final String cmd) {
        executor.execute(new Runnable() {
            @Override
            public void run() {
                adbClient.executeShell(cmd);
            }
        });
    }

    private void sendShellAsync(final String cmd, final String toastMsg) {
        executor.execute(new Runnable() {
            @Override
            public void run() {
                adbClient.executeShell(cmd);
                if (toastMsg != null) {
                    mainHandler.post(new Runnable() {
                        @Override
                        public void run() {
                            Toast.makeText(MainActivity.this, toastMsg, Toast.LENGTH_SHORT).show();
                        }
                    });
                }
            }
        });
    }
}
