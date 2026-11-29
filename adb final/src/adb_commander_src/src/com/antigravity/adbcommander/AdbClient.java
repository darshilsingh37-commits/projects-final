package com.antigravity.adbcommander;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.util.Log;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public class AdbClient {
    private static final String TAG = "AdbClient";
    private String host = "192.168.1.74";
    private int port = 5555;
    private boolean connected = false;

    // ADB Protocol Constants
    private static final int A_SYNC = 0x434e5953;
    private static final int A_CNXN = 0x4e584e43;
    private static final int A_OPEN = 0x4e45504f;
    private static final int A_OKAY = 0x59414b4f;
    private static final int A_CLSE = 0x45534c43;
    private static final int A_WRTE = 0x45545257;
    private static final int A_AUTH = 0x48545541;

    private static final int A_VERSION = 0x01000000;
    private static final int MAX_PAYLOAD = 4096;

    public AdbClient(String host, int port) {
        this.host = host;
        this.port = port;
    }

    public void setTarget(String host, int port) {
        this.host = host;
        this.port = port;
    }

    public String getHost() { return host; }
    public int getPort() { return port; }
    public boolean isConnected() { return connected; }

    public synchronized boolean testConnection() {
        try {
            Socket socket = new Socket();
            socket.connect(new InetSocketAddress(host, port), 2500);
            socket.close();
            connected = true;
            return true;
        } catch (Exception e) {
            connected = false;
            return false;
        }
    }

    public synchronized void disconnect() {
        connected = false;
    }

    /**
     * Executes a shell command on the target device over ADB protocol.
     */
    public synchronized String executeShell(String cmd) {
        try {
            Socket socket = new Socket();
            socket.connect(new InetSocketAddress(host, port), 4000);
            socket.setSoTimeout(6000);

            OutputStream out = socket.getOutputStream();
            InputStream in = socket.getInputStream();

            // 1. Send CNXN
            byte[] banner = "host::ADBCommanderMobile\0".getBytes("UTF-8");
            sendPacket(out, A_CNXN, A_VERSION, MAX_PAYLOAD, banner);

            // Read response
            AdbPacket resp = readPacket(in);
            if (resp == null) {
                socket.close();
                return "Error: Device closed connection on CNXN.";
            }

            // If AUTH required or accepted
            if (resp.command == A_AUTH) {
                // Device requires authentication - send empty or token response
                // If device has adb_keys pre-authorized, it proceeds; otherwise device displays prompt.
                sendPacket(out, A_CNXN, A_VERSION, MAX_PAYLOAD, banner);
            }

            // 2. Open shell stream
            byte[] service = ("shell:" + cmd + "\0").getBytes("UTF-8");
            int localId = 1;
            sendPacket(out, A_OPEN, localId, 0, service);

            // 3. Read output until CLSE
            ByteArrayOutputStream outputBuffer = new ByteArrayOutputStream();
            int remoteId = 0;
            boolean open = true;

            long start = System.currentTimeMillis();
            while (open && (System.currentTimeMillis() - start < 15000)) {
                AdbPacket pkt = readPacket(in);
                if (pkt == null) break;

                if (pkt.command == A_OKAY) {
                    remoteId = pkt.arg0;
                } else if (pkt.command == A_WRTE) {
                    if (pkt.payload != null && pkt.payload.length > 0) {
                        outputBuffer.write(pkt.payload);
                    }
                    // Acknowledge WRTE with OKAY
                    sendPacket(out, A_OKAY, localId, pkt.arg0, null);
                } else if (pkt.command == A_CLSE) {
                    sendPacket(out, A_CLSE, localId, pkt.arg0, null);
                    open = false;
                }
            }

            socket.close();
            connected = true;
            String result = new String(outputBuffer.toByteArray(), "UTF-8").trim();
            return result.isEmpty() ? "OK" : result;

        } catch (Exception e) {
            Log.e(TAG, "Shell execution failed: " + e.getMessage());
            // Fallback: check if local adb binary or toybox is available
            return executeFallback(cmd);
        }
    }

    /**
     * Lists files and directories at remote path using shell ls.
     */
    public synchronized String listDirectory(String path) {
        if (path == null || path.isEmpty()) path = "/sdcard/";
        return executeShell("ls -la \"" + path + "\"");
    }

    /**
     * Pulls a remote file to local storage.
     */
    public synchronized boolean pullFile(String remotePath, File outFile) {
        try {
            String b64 = executeShell("base64 \"" + remotePath + "\" 2>/dev/null");
            if (b64 != null && !b64.isEmpty()) {
                byte[] data = android.util.Base64.decode(b64.trim(), android.util.Base64.DEFAULT);
                if (data != null && data.length > 0) {
                    if (outFile.getParentFile() != null && !outFile.getParentFile().exists()) {
                        outFile.getParentFile().mkdirs();
                    }
                    java.io.FileOutputStream fos = new java.io.FileOutputStream(outFile);
                    fos.write(data);
                    fos.flush();
                    fos.close();
                    return true;
                }
            }
        } catch (Exception e) {
            Log.e(TAG, "Failed to pull file: " + e.getMessage());
        }
        return false;
    }

    /**
     * Captures a screenshot from the target device via 'screencap -p'
     */
    public synchronized Bitmap captureScreen() {
        try {
            Socket socket = new Socket();
            socket.connect(new InetSocketAddress(host, port), 4000);
            socket.setSoTimeout(10000);

            OutputStream out = socket.getOutputStream();
            InputStream in = socket.getInputStream();

            // CNXN
            byte[] banner = "host::ADBCommanderMobile\0".getBytes("UTF-8");
            sendPacket(out, A_CNXN, A_VERSION, MAX_PAYLOAD, banner);
            readPacket(in);

            // Open screencap -p
            byte[] service = "shell:screencap -p\0".getBytes("UTF-8");
            int localId = 2;
            sendPacket(out, A_OPEN, localId, 0, service);

            ByteArrayOutputStream pngBuffer = new ByteArrayOutputStream();
            boolean open = true;
            long start = System.currentTimeMillis();

            while (open && (System.currentTimeMillis() - start < 12000)) {
                AdbPacket pkt = readPacket(in);
                if (pkt == null) break;

                if (pkt.command == A_WRTE) {
                    if (pkt.payload != null) {
                        pngBuffer.write(pkt.payload);
                    }
                    sendPacket(out, A_OKAY, localId, pkt.arg0, null);
                } else if (pkt.command == A_CLSE) {
                    sendPacket(out, A_CLSE, localId, pkt.arg0, null);
                    open = false;
                }
            }

            socket.close();
            byte[] pngData = pngBuffer.toByteArray();
            if (pngData.length > 100) {
                // Normalize carriage returns that Android shell might inject (0x0D 0x0A -> 0x0A)
                byte[] cleanPng = fixPngCarriageReturns(pngData);
                return BitmapFactory.decodeByteArray(cleanPng, 0, cleanPng.length);
            }
        } catch (Exception e) {
            Log.e(TAG, "Screen capture failed: " + e.getMessage());
        }
        return null;
    }

    private byte[] fixPngCarriageReturns(byte[] data) {
        // Fix for Android ADB shell CRLF mangling: 0x0D 0x0A -> 0x0A
        ByteArrayOutputStream bos = new ByteArrayOutputStream(data.length);
        for (int i = 0; i < data.length; i++) {
            if (data[i] == 0x0D && i + 1 < data.length && data[i + 1] == 0x0A) {
                // Skip the 0x0D
                continue;
            }
            bos.write(data[i]);
        }
        return bos.toByteArray();
    }

    private String executeFallback(String cmd) {
        try {
            // Attempt executing via local adb command if present on host device
            Process p = Runtime.getRuntime().exec(new String[]{"adb", "-s", host + ":" + port, "shell", cmd});
            p.waitFor();
            InputStream is = p.getInputStream();
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[1024];
            int r;
            while ((r = is.read(buf)) != -1) {
                bos.write(buf, 0, r);
            }
            String res = new String(bos.toByteArray(), "UTF-8").trim();
            if (!res.isEmpty()) return res;
        } catch (Exception ignored) {}
        return "Connection failed to " + host + ":" + port;
    }

    // ADB Packet Helper
    private static class AdbPacket {
        int command;
        int arg0;
        int arg1;
        int dataLength;
        int dataCrc;
        int magic;
        byte[] payload;
    }

    private void sendPacket(OutputStream out, int cmd, int arg0, int arg1, byte[] payload) throws Exception {
        int len = payload != null ? payload.length : 0;
        int crc = 0;
        if (payload != null) {
            for (byte b : payload) {
                crc += (b & 0xFF);
            }
        }
        int magic = cmd ^ 0xFFFFFFFF;

        ByteBuffer header = ByteBuffer.allocate(24).order(ByteOrder.LITTLE_ENDIAN);
        header.putInt(cmd);
        header.putInt(arg0);
        header.putInt(arg1);
        header.putInt(len);
        header.putInt(crc);
        header.putInt(magic);

        out.write(header.array());
        if (len > 0) {
            out.write(payload);
        }
        out.flush();
    }

    private AdbPacket readPacket(InputStream in) throws Exception {
        byte[] headerBytes = new byte[24];
        int read = 0;
        while (read < 24) {
            int r = in.read(headerBytes, read, 24 - read);
            if (r == -1) return null;
            read += r;
        }

        ByteBuffer bb = ByteBuffer.wrap(headerBytes).order(ByteOrder.LITTLE_ENDIAN);
        AdbPacket p = new AdbPacket();
        p.command = bb.getInt();
        p.arg0 = bb.getInt();
        p.arg1 = bb.getInt();
        p.dataLength = bb.getInt();
        p.dataCrc = bb.getInt();
        p.magic = bb.getInt();

        if (p.dataLength > 0 && p.dataLength < 1048576) {
            p.payload = new byte[p.dataLength];
            int pRead = 0;
            while (pRead < p.dataLength) {
                int r = in.read(p.payload, pRead, p.dataLength - pRead);
                if (r == -1) break;
                pRead += r;
            }
        }
        return p;
    }
}
