package com.darshil.homecctv;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.graphics.ImageFormat;
import android.graphics.Rect;
import android.graphics.YuvImage;
import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.CameraCaptureSession;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraDevice;
import android.hardware.camera2.CameraManager;
import android.hardware.camera2.CaptureRequest;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.Image;
import android.media.ImageReader;
import android.media.MediaRecorder;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.PowerManager;
import android.util.Log;

import java.io.ByteArrayOutputStream;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.nio.ByteBuffer;
import java.util.Collections;
import java.util.Enumeration;

public class CctvService extends Service {
    private static final String TAG = "CctvService";
    private static final String CHANNEL_ID = "home_cctv_channel";
    private static final int NOTIF_ID = 1001;
    public static final int PORT = 8080;

    public static final String ACTION_START = "com.darshil.homecctv.START";
    public static final String ACTION_STOP = "com.darshil.homecctv.STOP";
    public static final String ACTION_SWITCH_CAM = "com.darshil.homecctv.SWITCH_CAM";
    public static final String ACTION_TOGGLE_TORCH = "com.darshil.homecctv.TOGGLE_TORCH";
    public static final String ACTION_TOGGLE_WAN = "com.darshil.homecctv.TOGGLE_WAN";

    public static volatile boolean isRunning = false;
    public static volatile String currentPin = "4829";
    public static volatile String wanUrl = null;
    public static volatile String wanUnlockIp = null;
    public static volatile String wanError = null;
    public static volatile boolean wanConnecting = false;
    public static volatile String syncCode = "226462darshil";

    private Thread heartbeatThread;

    private PowerManager.WakeLock wakeLock;
    private CctvHttpServer httpServer;
    private WanTunnelClient wanTunnel;

    private HandlerThread camThread;
    private Handler camHandler;
    private CameraManager cameraManager;
    private CameraDevice cameraDevice;
    private CameraCaptureSession captureSession;
    private ImageReader imageReader;
    private CaptureRequest.Builder previewRequestBuilder;

    private boolean useFrontCamera = false;
    private boolean torchOn = false;
    private String quality = "med";
    private int frameWidth = 640;
    private int frameHeight = 480;
    private int jpegQuality = 65;
    private long lastFrameTimeMs = 0;

    private Thread audioThread;
    private volatile boolean audioRunning = false;

    @Override
    public void onCreate() {
        super.onCreate();
        cameraManager = (CameraManager) getSystemService(Context.CAMERA_SERVICE);
        createNotificationChannel();
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent != null ? intent.getAction() : ACTION_START;
        if (ACTION_STOP.equals(action)) {
            stopSelf();
            return START_NOT_STICKY;
        } else if (ACTION_SWITCH_CAM.equals(action)) {
            switchCamera();
            return START_STICKY;
        } else if (ACTION_TOGGLE_TORCH.equals(action)) {
            toggleTorch();
            return START_STICKY;
        } else if (ACTION_TOGGLE_WAN.equals(action)) {
            toggleWanTunnel();
            return START_STICKY;
        }

        if (!isRunning) {
            if (intent != null && intent.hasExtra("sync_code")) {
                String c = intent.getStringExtra("sync_code");
                if (c != null && !c.trim().isEmpty()) {
                    syncCode = c.trim();
                }
            }
            if (syncCode == null || syncCode.trim().isEmpty()) {
                syncCode = "226462darshil";
            }
            startCctv();
            toggleWanTunnel();
        }
        return START_STICKY;
    }

    private void startCctv() {
        currentPin = String.valueOf(1000 + new java.util.Random().nextInt(9000));
        wanUrl = null;
        wanUnlockIp = null;
        wanError = null;
        wanConnecting = false;

        Notification notif = buildNotification("Streaming at " + getLocalIpUrls());
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(NOTIF_ID, notif,
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_CAMERA | ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE);
        } else {
            startForeground(NOTIF_ID, notif);
        }

        PowerManager pm = (PowerManager) getSystemService(Context.POWER_SERVICE);
        if (pm != null) {
            wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "HomeCctvCam::StreamLock");
            wakeLock.acquire();
        }

        httpServer = new CctvHttpServer(PORT, this);
        try {
            httpServer.start();
        } catch (Exception e) {
            Log.e(TAG, "HTTP server start failed", e);
            stopSelf();
            return;
        }

        camThread = new HandlerThread("Camera2Bg");
        camThread.start();
        camHandler = new Handler(camThread.getLooper());

        isRunning = true;
        openCamera();
        startAudioCapture();
        publishSyncInfo();
        startHeartbeat();
    }

    private void startHeartbeat() {
        heartbeatThread = new Thread(() -> {
            while (isRunning) {
                try {
                    Thread.sleep(45000);
                    if (isRunning) publishSyncInfo();
                } catch (InterruptedException e) {
                    break;
                }
            }
        }, "CctvHeartbeat");
        heartbeatThread.start();
    }

    private void openCamera() {
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            Log.e(TAG, "No camera permission");
            return;
        }
        closeCamera();
        try {
            String targetId = findCameraId(useFrontCamera);
            if (targetId == null) return;

            imageReader = ImageReader.newInstance(frameWidth, frameHeight, ImageFormat.YUV_420_888, 2);
            imageReader.setOnImageAvailableListener(reader -> {
                Image img = reader.acquireLatestImage();
                if (img == null) return;
                try {
                    long now = System.currentTimeMillis();
                    if (now - lastFrameTimeMs >= 60) {
                        lastFrameTimeMs = now;
                        byte[] jpeg = yuvToJpeg(img, jpegQuality);
                        if (jpeg != null && httpServer != null) {
                            httpServer.updateFrame(jpeg);
                        }
                    }
                } finally {
                    img.close();
                }
            }, camHandler);

            cameraManager.openCamera(targetId, new CameraDevice.StateCallback() {
                @Override
                public void onOpened(CameraDevice camera) {
                    cameraDevice = camera;
                    createCaptureSession();
                }

                @Override
                public void onDisconnected(CameraDevice camera) {
                    camera.close();
                    cameraDevice = null;
                }

                @Override
                public void onError(CameraDevice camera, int error) {
                    camera.close();
                    cameraDevice = null;
                }
            }, camHandler);
        } catch (Exception e) {
            Log.e(TAG, "openCamera error", e);
        }
    }

    private void createCaptureSession() {
        try {
            if (cameraDevice == null || imageReader == null) return;
            previewRequestBuilder = cameraDevice.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);
            previewRequestBuilder.addTarget(imageReader.getSurface());
            previewRequestBuilder.set(CaptureRequest.CONTROL_AF_MODE, CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_VIDEO);
            previewRequestBuilder.set(CaptureRequest.FLASH_MODE,
                    (!useFrontCamera && torchOn) ? CaptureRequest.FLASH_MODE_TORCH : CaptureRequest.FLASH_MODE_OFF);

            cameraDevice.createCaptureSession(
                    Collections.singletonList(imageReader.getSurface()),
                    new CameraCaptureSession.StateCallback() {
                        @Override
                        public void onConfigured(CameraCaptureSession session) {
                            captureSession = session;
                            try {
                                session.setRepeatingRequest(previewRequestBuilder.build(), null, camHandler);
                            } catch (CameraAccessException e) {
                                Log.e(TAG, "setRepeatingRequest failed", e);
                            }
                        }

                        @Override
                        public void onConfigureFailed(CameraCaptureSession session) {
                            Log.e(TAG, "CaptureSession configure failed");
                        }
                    },
                    camHandler
            );
        } catch (Exception e) {
            Log.e(TAG, "createCaptureSession error", e);
        }
    }

    private void closeCamera() {
        try {
            if (captureSession != null) {
                captureSession.close();
                captureSession = null;
            }
            if (cameraDevice != null) {
                cameraDevice.close();
                cameraDevice = null;
            }
            if (imageReader != null) {
                imageReader.close();
                imageReader = null;
            }
        } catch (Exception ignored) {}
    }

    private String findCameraId(boolean front) throws CameraAccessException {
        int wanted = front ? CameraCharacteristics.LENS_FACING_FRONT : CameraCharacteristics.LENS_FACING_BACK;
        String fallback = null;
        for (String id : cameraManager.getCameraIdList()) {
            if (fallback == null) fallback = id;
            CameraCharacteristics chars = cameraManager.getCameraCharacteristics(id);
            Integer facing = chars.get(CameraCharacteristics.LENS_FACING);
            if (facing != null && facing == wanted) {
                return id;
            }
        }
        return fallback;
    }

    public synchronized void switchCamera() {
        useFrontCamera = !useFrontCamera;
        if (useFrontCamera) torchOn = false;
        if (camHandler != null) {
            camHandler.post(this::openCamera);
        }
    }

    public synchronized boolean toggleTorch() {
        if (useFrontCamera) return false;
        torchOn = !torchOn;
        if (camHandler != null && captureSession != null && previewRequestBuilder != null) {
            camHandler.post(() -> {
                try {
                    previewRequestBuilder.set(CaptureRequest.FLASH_MODE,
                            torchOn ? CaptureRequest.FLASH_MODE_TORCH : CaptureRequest.FLASH_MODE_OFF);
                    captureSession.setRepeatingRequest(previewRequestBuilder.build(), null, camHandler);
                } catch (Exception e) {
                    Log.e(TAG, "toggleTorch error", e);
                }
            });
        }
        return torchOn;
    }

    public synchronized void setQuality(String q) {
        quality = q;
        if ("low".equals(q)) {
            frameWidth = 320; frameHeight = 240; jpegQuality = 50;
        } else if ("high".equals(q)) {
            frameWidth = 1280; frameHeight = 720; jpegQuality = 75;
        } else {
            frameWidth = 640; frameHeight = 480; jpegQuality = 65;
        }
        if (camHandler != null) {
            camHandler.post(this::openCamera);
        }
    }

    public String getCameraFacingLabel() { return useFrontCamera ? "front" : "back"; }
    public boolean isTorchOn() { return torchOn; }
    public String getQuality() { return quality; }
    public String getAccessPin() { return currentPin; }

    public synchronized void setWanEnabled(boolean enable) {
        if (!isRunning) return;
        boolean currentlyRunning = (wanTunnel != null && wanTunnel.isRunning());
        if (enable && !currentlyRunning) {
            toggleWanTunnel();
        } else if (!enable && currentlyRunning) {
            toggleWanTunnel();
            publishSyncInfo();
        }
    }

    public boolean isBatteryUnrestricted() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            PowerManager pm = (PowerManager) getSystemService(Context.POWER_SERVICE);
            return pm != null && pm.isIgnoringBatteryOptimizations(getPackageName());
        }
        return true;
    }

    public void requestIgnoreBatteryOptFromService() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M && !isBatteryUnrestricted()) {
            try {
                Intent i = new Intent(android.provider.Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS);
                i.setData(android.net.Uri.parse("package:" + getPackageName()));
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(i);
            } catch (Exception ignored) {}
        }
    }

    public String getStatusJson() {
        boolean camOk = checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED;
        boolean micOk = checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED;
        boolean wanOk = (wanTunnel != null && wanTunnel.isRunning());
        PowerManager pm = (PowerManager) getSystemService(Context.POWER_SERVICE);
        boolean screenOn = pm == null || pm.isInteractive();
        return "{\"facing\":\"" + getCameraFacingLabel() +
                "\",\"torch\":" + torchOn +
                ",\"quality\":\"" + quality +
                "\",\"wan_enabled\":" + wanOk +
                ",\"battery_unrestricted\":" + isBatteryUnrestricted() +
                ",\"camera_perm\":" + camOk +
                ",\"mic_perm\":" + micOk +
                ",\"screen_on\":" + screenOn +
                ",\"sync_code\":\"" + syncCode + "\"}";
    }

    public synchronized void toggleWanTunnel() {
        if (!isRunning) return;
        if (wanTunnel != null && wanTunnel.isRunning()) {
            wanTunnel.stop();
            wanTunnel = null;
            wanUrl = null;
            wanUnlockIp = null;
            wanError = null;
            wanConnecting = false;
        } else {
            wanConnecting = true;
            wanError = null;
            wanTunnel = new WanTunnelClient(PORT, () -> {
                wanConnecting = false;
                if (wanTunnel != null) {
                    wanUrl = wanTunnel.getPublicUrl();
                    wanUnlockIp = wanTunnel.getUnlockIp();
                    wanError = wanTunnel.getLastError();
                    publishSyncInfo();
                }
            });
            wanTunnel.start();
        }
    }

    private void publishSyncInfo() {
        final String code = syncCode != null ? syncCode.trim().replaceAll("[^a-zA-Z0-9_-]", "") : "";
        if (code.isEmpty()) return;
        new Thread(() -> {
            try {
                org.json.JSONObject payload = new org.json.JSONObject();
                payload.put("device", Build.MODEL);
                payload.put("local_url", getFirstLocalUrl());
                payload.put("wan_url", wanUrl != null ? wanUrl : "");
                payload.put("unlock_ip", wanUnlockIp != null ? wanUnlockIp : "");
                payload.put("pin", currentPin);
                payload.put("ts", System.currentTimeMillis());

                java.net.URL u = new java.net.URL("https://ntfy.sh/" + code);
                java.net.HttpURLConnection conn = (java.net.HttpURLConnection) u.openConnection();
                conn.setRequestMethod("POST");
                conn.setDoOutput(true);
                conn.setConnectTimeout(8000);
                conn.setReadTimeout(8000);
                byte[] bytes = payload.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8);
                try (java.io.OutputStream os = conn.getOutputStream()) {
                    os.write(bytes);
                }
                conn.getResponseCode();
                conn.disconnect();
            } catch (Exception e) {
                Log.e(TAG, "publishSyncInfo failed", e);
            }
        }, "CctvSyncPost").start();
    }

    private String getFirstLocalUrl() {
        String all = getLocalIpUrls();
        int pipe = all.indexOf(" | ");
        return pipe > 0 ? all.substring(0, pipe) : all;
    }

    private void startAudioCapture() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            Log.e(TAG, "No microphone permission");
            return;
        }
        audioRunning = true;
        audioThread = new Thread(() -> {
            int sampleRate = 16000;
            int minBuf = AudioRecord.getMinBufferSize(sampleRate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
            int bufSize = Math.max(minBuf, 2048);
            AudioRecord recorder = new AudioRecord(
                    MediaRecorder.AudioSource.MIC,
                    sampleRate,
                    AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT,
                    bufSize
            );
            if (recorder.getState() != AudioRecord.STATE_INITIALIZED) {
                Log.e(TAG, "AudioRecord init failed");
                return;
            }
            byte[] buf = new byte[640]; // 20ms low-latency PCM chunks
            recorder.startRecording();
            while (audioRunning) {
                int read = recorder.read(buf, 0, buf.length);
                if (read > 0 && httpServer != null) {
                    httpServer.broadcastAudio(buf, read);
                }
            }
            try {
                recorder.stop();
                recorder.release();
            } catch (Exception ignored) {}
        }, "CctvMicCapture");
        audioThread.start();
    }

    private byte[] yuvToJpeg(Image image, int qualityPct) {
        int width = image.getWidth();
        int height = image.getHeight();
        Image.Plane[] planes = image.getPlanes();
        ByteBuffer yBuf = planes[0].getBuffer();
        ByteBuffer uBuf = planes[1].getBuffer();
        ByteBuffer vBuf = planes[2].getBuffer();

        int yRowStride = planes[0].getRowStride();
        int uvRowStride = planes[1].getRowStride();
        int uvPixelStride = planes[1].getPixelStride();

        byte[] nv21 = new byte[width * height * 3 / 2];
        int pos = 0;

        if (yRowStride == width) {
            yBuf.get(nv21, 0, width * height);
            pos = width * height;
        } else {
            for (int r = 0; r < height; r++) {
                yBuf.position(r * yRowStride);
                yBuf.get(nv21, pos, width);
                pos += width;
            }
        }

        int chromaH = height / 2;
        int chromaW = width / 2;
        for (int r = 0; r < chromaH; r++) {
            int rowOffset = r * uvRowStride;
            for (int c = 0; c < chromaW; c++) {
                int idx = rowOffset + c * uvPixelStride;
                nv21[pos++] = vBuf.get(idx);
                nv21[pos++] = uBuf.get(idx);
            }
        }

        YuvImage yuvImage = new YuvImage(nv21, ImageFormat.NV21, width, height, null);
        ByteArrayOutputStream baos = new ByteArrayOutputStream();
        yuvImage.compressToJpeg(new Rect(0, 0, width, height), qualityPct, baos);
        return baos.toByteArray();
    }

    public static String getLocalIpUrls() {
        StringBuilder sb = new StringBuilder();
        try {
            Enumeration<NetworkInterface> en = NetworkInterface.getNetworkInterfaces();
            while (en.hasMoreElements()) {
                NetworkInterface intf = en.nextElement();
                if (!intf.isUp() || intf.isLoopback()) continue;
                Enumeration<InetAddress> addrs = intf.getInetAddresses();
                while (addrs.hasMoreElements()) {
                    InetAddress addr = addrs.nextElement();
                    if (addr instanceof Inet4Address && !addr.isLoopbackAddress()) {
                        if (sb.length() > 0) sb.append(" | ");
                        sb.append("http://").append(addr.getHostAddress()).append(":").append(PORT);
                    }
                }
            }
        } catch (Exception ignored) {}
        return sb.length() > 0 ? sb.toString() : "http://127.0.0.1:" + PORT;
    }

    private void createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationChannel ch = new NotificationChannel(
                    CHANNEL_ID,
                    "Home CCTV Streaming",
                    NotificationManager.IMPORTANCE_LOW
            );
            NotificationManager nm = getSystemService(NotificationManager.class);
            if (nm != null) nm.createNotificationChannel(ch);
        }
    }

    private Notification buildNotification(String text) {
        Intent openIntent = new Intent(this, MainActivity.class);
        PendingIntent piOpen = PendingIntent.getActivity(this, 0, openIntent, PendingIntent.FLAG_IMMUTABLE);

        Intent stopIntent = new Intent(this, CctvService.class);
        stopIntent.setAction(ACTION_STOP);
        PendingIntent piStop = PendingIntent.getService(this, 1, stopIntent, PendingIntent.FLAG_IMMUTABLE);

        Notification.Builder b = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                ? new Notification.Builder(this, CHANNEL_ID)
                : new Notification.Builder(this);

        return b.setContentTitle("Home CCTV Cam Active")
                .setContentText(text)
                .setSmallIcon(R.drawable.ic_launcher)
                .setContentIntent(piOpen)
                .setOngoing(true)
                .addAction(new Notification.Action.Builder(null, "Stop", piStop).build())
                .build();
    }

    @Override
    public void onDestroy() {
        isRunning = false;
        audioRunning = false;
        if (heartbeatThread != null) {
            heartbeatThread.interrupt();
            heartbeatThread = null;
        }
        closeCamera();
        if (camThread != null) {
            camThread.quitSafely();
            camThread = null;
        }
        if (wanTunnel != null) {
            wanTunnel.stop();
            wanTunnel = null;
        }
        wanUrl = null;
        wanUnlockIp = null;
        wanError = null;
        wanConnecting = false;
        if (httpServer != null) {
            httpServer.stop();
            httpServer = null;
        }
        if (wakeLock != null && wakeLock.isHeld()) {
            wakeLock.release();
        }
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
