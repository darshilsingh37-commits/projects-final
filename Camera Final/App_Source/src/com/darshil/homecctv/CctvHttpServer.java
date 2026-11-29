package com.darshil.homecctv;

import android.util.Log;

import java.io.BufferedOutputStream;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class CctvHttpServer {
    private static final String TAG = "CctvHttpServer";
    private final int port;
    private final CctvService service;
    private ServerSocket serverSocket;
    private volatile boolean running = false;
    private ExecutorService executor;

    private volatile byte[] latestFrame = null;
    private volatile long frameSeq = 0;
    private final Object frameLock = new Object();

    private final CopyOnWriteArrayList<ArrayBlockingQueue<byte[]>> audioClients = new CopyOnWriteArrayList<>();

    public CctvHttpServer(int port, CctvService service) {
        this.port = port;
        this.service = service;
    }

    public void start() throws IOException {
        running = true;
        serverSocket = new ServerSocket(port);
        executor = Executors.newCachedThreadPool();
        Thread acceptThread = new Thread(() -> {
            while (running) {
                try {
                    Socket client = serverSocket.accept();
                    executor.execute(() -> handleClient(client));
                } catch (IOException e) {
                    if (running) Log.e(TAG, "Accept error", e);
                }
            }
        }, "CctvHttpAccept");
        acceptThread.start();
    }

    public void stop() {
        running = false;
        try {
            if (serverSocket != null) serverSocket.close();
        } catch (IOException ignored) {}
        if (executor != null) executor.shutdownNow();
        audioClients.clear();
    }

    public void updateFrame(byte[] jpeg) {
        synchronized (frameLock) {
            latestFrame = jpeg;
            frameSeq++;
            frameLock.notifyAll();
        }
    }

    public void broadcastAudio(byte[] pcm, int length) {
        if (audioClients.isEmpty()) return;
        byte[] copy = new byte[length];
        System.arraycopy(pcm, 0, copy, 0, length);
        for (ArrayBlockingQueue<byte[]> q : audioClients) {
            while (!q.offer(copy)) {
                q.poll(); // drop oldest chunk to stay real-time
            }
        }
    }

    private void handleClient(Socket socket) {
        try {
            socket.setTcpNoDelay(true);
            BufferedReader reader = new BufferedReader(new InputStreamReader(socket.getInputStream(), StandardCharsets.UTF_8));
            String requestLine = reader.readLine();
            if (requestLine == null || requestLine.isEmpty()) {
                socket.close();
                return;
            }
            String line;
            String cookieHeader = "";
            while ((line = reader.readLine()) != null && !line.isEmpty()) {
                if (line.toLowerCase().startsWith("cookie:")) {
                    cookieHeader = line.substring(7).trim();
                }
            }

            String[] parts = requestLine.split(" ");
            String rawPath = parts.length > 1 ? parts[1] : "/";
            String path = rawPath.contains("?") ? rawPath.substring(0, rawPath.indexOf("?")) : rawPath;
            String query = rawPath.contains("?") ? rawPath.substring(rawPath.indexOf("?") + 1) : "";

            OutputStream out = new BufferedOutputStream(socket.getOutputStream());

            String pin = service.getAccessPin();
            boolean pinInQuery = query.contains("pin=" + pin);
            boolean pinInCookie = cookieHeader.contains("cctv_pin=" + pin);
            if (!pinInQuery && !pinInCookie) {
                sendPinPage(out);
                socket.close();
                return;
            }

            if (path.equals("/") || path.startsWith("/index")) {
                sendHtml(out, pinInQuery ? pin : null);
                socket.close();
            } else if (path.equals("/video.mjpg")) {
                streamMjpeg(out, socket);
            } else if (path.equals("/audio.pcm")) {
                streamPcm(socket.getOutputStream(), socket);
            } else if (path.equals("/audio.wav")) {
                streamWav(out, socket);
            } else if (path.equals("/shot.jpg")) {
                sendSnapshot(out);
                socket.close();
            } else if (path.equals("/api/switch")) {
                service.switchCamera();
                sendJson(out, "{\"ok\":true,\"facing\":\"" + service.getCameraFacingLabel() + "\"}");
                socket.close();
            } else if (path.equals("/api/torch")) {
                boolean torch = service.toggleTorch();
                sendJson(out, "{\"ok\":true,\"torch\":" + torch + "}");
                socket.close();
            } else if (path.equals("/api/wan")) {
                boolean enable = !query.contains("enable=0");
                service.setWanEnabled(enable);
                sendJson(out, "{\"ok\":true,\"wan_enabled\":" + enable + "}");
                socket.close();
            } else if (path.equals("/api/battery")) {
                service.requestIgnoreBatteryOptFromService();
                sendJson(out, "{\"ok\":true,\"battery_unrestricted\":" + service.isBatteryUnrestricted() + "}");
                socket.close();
            } else if (path.startsWith("/api/quality")) {
                String q = "med";
                if (query.contains("q=low")) q = "low";
                else if (query.contains("q=high")) q = "high";
                service.setQuality(q);
                sendJson(out, "{\"ok\":true,\"quality\":\"" + q + "\"}");
                socket.close();
            } else if (path.equals("/api/status")) {
                sendJson(out, service.getStatusJson());
                socket.close();
            } else {
                String notFound = "HTTP/1.1 404 Not Found\r\nContent-Length: 9\r\n\r\nNot Found";
                out.write(notFound.getBytes(StandardCharsets.UTF_8));
                out.flush();
                socket.close();
            }
        } catch (Exception e) {
            try { socket.close(); } catch (IOException ignored) {}
        }
    }

    private void sendPinPage(OutputStream out) throws IOException {
        String html = "<!DOCTYPE html><html><head><meta charset='utf-8'>" +
                "<meta name='viewport' content='width=device-width,initial-scale=1'>" +
                "<title>Home CCTV Login</title>" +
                "<style>body{margin:0;background:#0f172a;color:#e2e8f0;font-family:system-ui,sans-serif;display:flex;justify-content:center;align-items:center;height:100vh}" +
                ".card{background:#1e293b;padding:24px;border-radius:12px;width:280px;text-align:center}" +
                "input{width:100%;padding:12px;font-size:20px;text-align:center;border-radius:8px;border:none;margin:12px 0;box-sizing:border-box}" +
                "button{width:100%;padding:12px;border:none;border-radius:8px;background:#0ea5e9;color:#fff;font-weight:bold;font-size:16px;cursor:pointer}</style></head>" +
                "<body><div class='card'><h3>Home CCTV PIN</h3>" +
                "<form method='GET' action='/'><input name='pin' type='password' inputmode='numeric' placeholder='Enter 4-digit PIN' autofocus>" +
                "<button type='submit'>Unlock Feed</button></form></div></body></html>";
        byte[] bytes = html.getBytes(StandardCharsets.UTF_8);
        String header = "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: " + bytes.length + "\r\n\r\n";
        out.write(header.getBytes(StandardCharsets.UTF_8));
        out.write(bytes);
        out.flush();
    }

    private void sendHtml(OutputStream out, String setCookiePin) throws IOException {
        String html = "<!DOCTYPE html><html><head><meta charset='utf-8'>" +
                "<meta name='viewport' content='width=device-width,initial-scale=1'>" +
                "<title>Home CCTV Live</title>" +
                "<style>" +
                "body{margin:0;background:#0f172a;color:#e2e8f0;font-family:system-ui,sans-serif;display:flex;flex-direction:column;align-items:center;padding:12px}" +
                "h2{margin:8px 0;color:#38bdf8;font-size:18px}" +
                ".box{width:100%;max-width:720px;background:#1e293b;border-radius:12px;padding:12px;box-sizing:border-box}" +
                ".vidwrap{width:100%;background:#000;border-radius:8px;overflow:hidden;display:flex;justify-content:center;align-items:center;min-height:240px}" +
                "img{max-width:100%;max-height:70vh;transition:transform 0.2s}" +
                ".row{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}" +
                "button{flex:1;min-width:110px;padding:10px;border:none;border-radius:8px;background:#334155;color:#fff;font-weight:600;cursor:pointer}" +
                "button:active{opacity:0.8}.primary{background:#0ea5e9}" +
                "audio{width:100%;margin-top:12px}" +
                ".status{font-size:12px;color:#94a3b8;margin-top:8px;text-align:center}" +
                "</style></head><body>" +
                "<div class='box'>" +
                "<h2>Home CCTV Live Feed</h2>" +
                "<div class='vidwrap'><img id='cam' src='/video.mjpg' alt='Live Feed'></div>" +
                "<audio id='aud' controls preload='none'><source src='/audio.wav' type='audio/wav'></audio>" +
                "<div class='row'>" +
                "<button class='primary' onclick='enableAudio()'>Listen Live Mic</button>" +
                "<button onclick='api(\"/api/switch\")'>Switch Cam</button>" +
                "<button onclick='api(\"/api/torch\")'>Flashlight</button>" +
                "<button onclick='rotateCam()'>Rotate 90&deg;</button>" +
                "<button onclick='window.open(\"/shot.jpg\",\"_blank\")'>Snapshot</button>" +
                "</div>" +
                "<div class='row'>" +
                "<button onclick='api(\"/api/quality?q=low\")'>Low (Fast)</button>" +
                "<button onclick='api(\"/api/quality?q=med\")'>Medium</button>" +
                "<button onclick='api(\"/api/quality?q=high\")'>High (720p)</button>" +
                "</div>" +
                "<div class='status' id='st'>Connected</div>" +
                "</div>" +
                "<script>" +
                "let deg=0;" +
                "function rotateCam(){deg=(deg+90)%360;document.getElementById('cam').style.transform='rotate('+deg+'deg)';}" +
                "function enableAudio(){const a=document.getElementById('aud');a.src='/audio.wav?t='+Date.now();a.play().catch(e=>alert('Tap Play on audio bar: '+e));}" +
                "async function api(u){const r=await fetch(u);const j=await r.json();document.getElementById('st').innerText=JSON.stringify(j);}" +
                "</script></body></html>";

        byte[] bytes = html.getBytes(StandardCharsets.UTF_8);
        String cookieLine = setCookiePin != null ? ("Set-Cookie: cctv_pin=" + setCookiePin + "; Path=/; SameSite=Lax\r\n") : "";
        String header = "HTTP/1.1 200 OK\r\n" +
                "Content-Type: text/html; charset=utf-8\r\n" +
                "Content-Length: " + bytes.length + "\r\n" +
                cookieLine +
                "Cache-Control: no-cache\r\n\r\n";
        out.write(header.getBytes(StandardCharsets.UTF_8));
        out.write(bytes);
        out.flush();
    }

    private void sendJson(OutputStream out, String json) throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        String header = "HTTP/1.1 200 OK\r\n" +
                "Content-Type: application/json\r\n" +
                "Content-Length: " + bytes.length + "\r\n" +
                "Cache-Control: no-cache\r\n\r\n";
        out.write(header.getBytes(StandardCharsets.UTF_8));
        out.write(bytes);
        out.flush();
    }

    private void sendSnapshot(OutputStream out) throws IOException {
        byte[] frame = latestFrame;
        if (frame == null) {
            String err = "HTTP/1.1 503 Service Unavailable\r\nContent-Length: 8\r\n\r\nNo frame";
            out.write(err.getBytes(StandardCharsets.UTF_8));
            out.flush();
            return;
        }
        String header = "HTTP/1.1 200 OK\r\n" +
                "Content-Type: image/jpeg\r\n" +
                "Content-Length: " + frame.length + "\r\n" +
                "Cache-Control: no-cache\r\n\r\n";
        out.write(header.getBytes(StandardCharsets.UTF_8));
        out.write(frame);
        out.flush();
    }

    private void streamMjpeg(OutputStream out, Socket socket) {
        try {
            String header = "HTTP/1.1 200 OK\r\n" +
                    "Content-Type: multipart/x-mixed-replace; boundary=cctvframe\r\n" +
                    "Cache-Control: no-cache, no-store, must-revalidate\r\n" +
                    "Connection: close\r\n\r\n";
            out.write(header.getBytes(StandardCharsets.UTF_8));
            out.flush();

            long lastSeq = -1;
            while (running && !socket.isClosed()) {
                byte[] frame;
                synchronized (frameLock) {
                    while (running && frameSeq == lastSeq) {
                        frameLock.wait(1000);
                    }
                    frame = latestFrame;
                    lastSeq = frameSeq;
                }
                if (frame != null) {
                    String partHeader = "--cctvframe\r\n" +
                            "Content-Type: image/jpeg\r\n" +
                            "Content-Length: " + frame.length + "\r\n\r\n";
                    out.write(partHeader.getBytes(StandardCharsets.UTF_8));
                    out.write(frame);
                    out.write("\r\n".getBytes(StandardCharsets.UTF_8));
                    out.flush();
                }
            }
        } catch (Exception ignored) {
        } finally {
            try { socket.close(); } catch (IOException ignored) {}
        }
    }

    private void streamPcm(OutputStream rawOut, Socket socket) {
        ArrayBlockingQueue<byte[]> queue = new ArrayBlockingQueue<>(8);
        audioClients.add(queue);
        try {
            String header = "HTTP/1.1 200 OK\r\n" +
                    "Content-Type: application/octet-stream\r\n" +
                    "Cache-Control: no-cache, no-store\r\n" +
                    "Connection: close\r\n\r\n";
            rawOut.write(header.getBytes(StandardCharsets.UTF_8));
            rawOut.flush();

            while (running && !socket.isClosed()) {
                byte[] pcm = queue.take();
                rawOut.write(pcm);
                rawOut.flush();
            }
        } catch (Exception ignored) {
        } finally {
            audioClients.remove(queue);
            try { socket.close(); } catch (IOException ignored) {}
        }
    }

    private void streamWav(OutputStream out, Socket socket) {
        ArrayBlockingQueue<byte[]> queue = new ArrayBlockingQueue<>(32);
        audioClients.add(queue);
        try {
            String header = "HTTP/1.1 200 OK\r\n" +
                    "Content-Type: audio/wav\r\n" +
                    "Cache-Control: no-cache, no-store\r\n" +
                    "Connection: close\r\n\r\n";
            out.write(header.getBytes(StandardCharsets.UTF_8));
            out.write(buildWavHeader(16000, 1, 16));
            out.flush();

            while (running && !socket.isClosed()) {
                byte[] pcm = queue.take();
                out.write(pcm);
                out.flush();
            }
        } catch (Exception ignored) {
        } finally {
            audioClients.remove(queue);
            try { socket.close(); } catch (IOException ignored) {}
        }
    }

    private byte[] buildWavHeader(int sampleRate, int channels, int bitsPerSample) {
        int byteRate = sampleRate * channels * bitsPerSample / 8;
        int blockAlign = channels * bitsPerSample / 8;
        int dataSize = 0x7FFFF000;
        int totalSize = dataSize + 36;
        byte[] h = new byte[44];
        h[0] = 'R'; h[1] = 'I'; h[2] = 'F'; h[3] = 'F';
        h[4] = (byte) (totalSize & 0xff);
        h[5] = (byte) ((totalSize >> 8) & 0xff);
        h[6] = (byte) ((totalSize >> 16) & 0xff);
        h[7] = (byte) ((totalSize >> 24) & 0xff);
        h[8] = 'W'; h[9] = 'A'; h[10] = 'V'; h[11] = 'E';
        h[12] = 'f'; h[13] = 'm'; h[14] = 't'; h[15] = ' ';
        h[16] = 16; h[17] = 0; h[18] = 0; h[19] = 0;
        h[20] = 1; h[21] = 0;
        h[22] = (byte) channels; h[23] = 0;
        h[24] = (byte) (sampleRate & 0xff);
        h[25] = (byte) ((sampleRate >> 8) & 0xff);
        h[26] = (byte) ((sampleRate >> 16) & 0xff);
        h[27] = (byte) ((sampleRate >> 24) & 0xff);
        h[28] = (byte) (byteRate & 0xff);
        h[29] = (byte) ((byteRate >> 8) & 0xff);
        h[30] = (byte) ((byteRate >> 16) & 0xff);
        h[31] = (byte) ((byteRate >> 24) & 0xff);
        h[32] = (byte) blockAlign; h[33] = 0;
        h[34] = (byte) bitsPerSample; h[35] = 0;
        h[36] = 'd'; h[37] = 'a'; h[38] = 't'; h[39] = 'a';
        h[40] = (byte) (dataSize & 0xff);
        h[41] = (byte) ((dataSize >> 8) & 0xff);
        h[42] = (byte) ((dataSize >> 16) & 0xff);
        h[43] = (byte) ((dataSize >> 24) & 0xff);
        return h;
    }
}
