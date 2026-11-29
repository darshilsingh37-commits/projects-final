package com.darshil.homecctv;

import android.util.Log;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.Socket;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public class WanTunnelClient {
    private static final String TAG = "WanTunnelClient";
    private static final String TUNNEL_HOST = "localtunnel.me";
    private static final int MAX_STANDBY = 6;

    private final int localPort;
    private volatile boolean running = false;
    private volatile String publicUrl = null;
    private volatile String unlockIp = null;
    private volatile String lastError = null;
    private int remotePort = 0;
    private ExecutorService executor;
    private final AtomicInteger standbyCount = new AtomicInteger(0);

    public interface Listener {
        void onTunnelStateChanged();
    }

    private final Listener listener;

    public WanTunnelClient(int localPort, Listener listener) {
        this.localPort = localPort;
        this.listener = listener;
    }

    public String getPublicUrl() { return publicUrl; }
    public String getUnlockIp() { return unlockIp; }
    public String getLastError() { return lastError; }
    public boolean isRunning() { return running; }

    public void start() {
        if (running) return;
        running = true;
        lastError = null;
        publicUrl = null;
        executor = Executors.newCachedThreadPool();

        executor.execute(() -> {
            while (running) {
                try {
                    unlockIp = fetchText("https://api.ipify.org");
                } catch (Exception e) {
                    unlockIp = "Check whatismyip.com on CCTV phone";
                }

                try {
                    String jsonStr = fetchText("https://" + TUNNEL_HOST + "/?new");
                    JSONObject obj = new JSONObject(jsonStr);
                    remotePort = obj.getInt("port");
                    publicUrl = obj.getString("url");
                    lastError = null;
                    int maxConn = obj.optInt("max_conn_count", 4);
                    int poolSize = Math.max(2, Math.min(maxConn, MAX_STANDBY));

                    notifyListener();
                    for (int i = 0; i < poolSize; i++) {
                        spawnTunnelSocket();
                    }
                    break; // Connected!
                } catch (Exception e) {
                    Log.e(TAG, "WAN tunnel connect failed, retrying in 8s", e);
                    lastError = "Reconnecting... (" + e.getMessage() + ")";
                    notifyListener();
                    try { Thread.sleep(8000); } catch (InterruptedException ie) { break; }
                }
            }
        });
    }

    public void stop() {
        running = false;
        publicUrl = null;
        lastError = null;
        if (executor != null) {
            executor.shutdownNow();
            executor = null;
        }
        standbyCount.set(0);
        notifyListener();
    }

    private void spawnTunnelSocket() {
        if (!running || executor == null || executor.isShutdown()) return;
        executor.execute(() -> {
            Socket remoteSock = null;
            Socket localSock = null;
            boolean counted = true;
            standbyCount.incrementAndGet();
            try {
                remoteSock = new Socket(TUNNEL_HOST, remotePort);
                remoteSock.setTcpNoDelay(true);

                InputStream rIn = remoteSock.getInputStream();
                OutputStream rOut = remoteSock.getOutputStream();

                // Wait for first byte from remote client
                byte[] firstBuf = new byte[8192];
                int firstLen = rIn.read(firstBuf);
                if (firstLen <= 0 || !running) {
                    return;
                }

                // This socket is now active; replace it in standby pool
                standbyCount.decrementAndGet();
                counted = false;
                if (standbyCount.get() < MAX_STANDBY) {
                    spawnTunnelSocket();
                }

                localSock = new Socket("127.0.0.1", localPort);
                localSock.setTcpNoDelay(true);
                InputStream lIn = localSock.getInputStream();
                OutputStream lOut = localSock.getOutputStream();

                lOut.write(firstBuf, 0, firstLen);
                lOut.flush();

                final Socket fRemote = remoteSock;
                final Socket fLocal = localSock;

                Thread up = new Thread(() -> pipe(lIn, rOut, fLocal, fRemote), "WanPipeUp");
                up.start();
                pipe(rIn, lOut, fRemote, fLocal);
                up.join(1000);
            } catch (Exception ignored) {
            } finally {
                if (counted) standbyCount.decrementAndGet();
                closeQuietly(remoteSock);
                closeQuietly(localSock);
                if (running && standbyCount.get() < 2) {
                    try { Thread.sleep(400); } catch (InterruptedException ignored) {}
                    spawnTunnelSocket();
                }
            }
        });
    }

    private void pipe(InputStream in, OutputStream out, Socket s1, Socket s2) {
        byte[] buf = new byte[16384];
        try {
            int n;
            while (running && (n = in.read(buf)) != -1) {
                out.write(buf, 0, n);
                out.flush();
            }
        } catch (IOException ignored) {
        } finally {
            closeQuietly(s1);
            closeQuietly(s2);
        }
    }

    private String fetchText(String urlStr) throws IOException {
        HttpURLConnection conn = (HttpURLConnection) new URL(urlStr).openConnection();
        conn.setConnectTimeout(8000);
        conn.setReadTimeout(8000);
        conn.setRequestProperty("User-Agent", "HomeCctvCam/1.0");
        try (BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8))) {
            StringBuilder sb = new StringBuilder();
            String line;
            while ((line = br.readLine()) != null) sb.append(line);
            return sb.toString().trim();
        } finally {
            conn.disconnect();
        }
    }

    private void notifyListener() {
        if (listener != null) listener.onTunnelStateChanged();
    }

    private void closeQuietly(Socket s) {
        if (s != null) {
            try { s.close(); } catch (IOException ignored) {}
        }
    }
}
