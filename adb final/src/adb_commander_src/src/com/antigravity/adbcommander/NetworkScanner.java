package com.antigravity.adbcommander;

import java.io.BufferedReader;
import java.io.FileReader;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

/**
 * Universal Local Wi-Fi Device Scanner for Android.
 * Discovers connected devices (IP, MAC, Vendor) WITHOUT needing router password!
 * Works by reading /proc/net/arp combined with high-speed multi-threaded subnet socket probes.
 */
public class NetworkScanner {

    public static class DiscoveredDevice {
        public String ip;
        public String mac;
        public String vendor;

        public DiscoveredDevice(String ip, String mac, String vendor) {
            this.ip = ip;
            this.mac = mac;
            this.vendor = vendor;
        }
    }

    private static final Map<String, String> MAC_OUIs = new HashMap<>();
    static {
        MAC_OUIs.put("44:99:5B", "GX Group / Airtel Gateway");
        MAC_OUIs.put("C2:64:89", "Xiaomi / POCO Phone");
        MAC_OUIs.put("FA:8F:97", "Android / Smart TV");
        MAC_OUIs.put("36:A6:47", "Connected Wi-Fi Device");
        MAC_OUIs.put("CA:96:F1", "Local Wi-Fi Client");
        MAC_OUIs.put("F4:65:65", "Xiaomi Communications");
        MAC_OUIs.put("70:70:8B", "Xiaomi Communications");
        MAC_OUIs.put("88:C9:D0", "Xiaomi Communications");
        MAC_OUIs.put("D8:32:14", "Xiaomi Communications");
        MAC_OUIs.put("AC:C1:EE", "Samsung Electronics");
        MAC_OUIs.put("50:01:D9", "Samsung Electronics");
        MAC_OUIs.put("30:07:4D", "Samsung Electronics");
        MAC_OUIs.put("F8:FF:C2", "Apple, Inc.");
        MAC_OUIs.put("B8:27:EB", "Raspberry Pi Foundation");
        MAC_OUIs.put("DC:A6:32", "Raspberry Pi Foundation");
        MAC_OUIs.put("E4:5F:01", "Raspberry Pi Foundation");
        MAC_OUIs.put("24:0A:C4", "Espressif IoT (ESP32)");
        MAC_OUIs.put("30:AE:A4", "Espressif IoT");
        MAC_OUIs.put("84:CC:A8", "Espressif IoT");
        MAC_OUIs.put("50:02:91", "TP-Link Corporation");
        MAC_OUIs.put("E8:48:B8", "TP-Link Corporation");
        MAC_OUIs.put("54:E6:FC", "TP-Link Technologies");
        MAC_OUIs.put("D4:6E:0E", "TP-Link Technologies");
        MAC_OUIs.put("60:32:B1", "Intel Corporate");
        MAC_OUIs.put("F4:D1:08", "Intel Corporate");
        MAC_OUIs.put("00:1A:11", "Google (Chromecast/Nest)");
        MAC_OUIs.put("F4:F5:DB", "Google, Inc.");
    }

    public static String lookupVendor(String mac) {
        if (mac == null || mac.length() < 8) return "Unknown Device";
        String prefix = mac.toUpperCase().substring(0, 8).replace("-", ":");
        String vendor = MAC_OUIs.get(prefix);
        return vendor != null ? vendor : "Generic Wi-Fi Device";
    }

    public static Map<String, String> readArpTable() {
        Map<String, String> map = new HashMap<>();
        try {
            BufferedReader br = new BufferedReader(new FileReader("/proc/net/arp"));
            String line;
            while ((line = br.readLine()) != null) {
                String[] parts = line.trim().split("\\s+");
                if (parts.length >= 4 && !parts[0].equalsIgnoreCase("IP")) {
                    String ip = parts[0];
                    String mac = parts[3].toUpperCase();
                    if (!mac.equals("00:00:00:00:00:00") && mac.length() == 17) {
                        map.put(ip, mac);
                    }
                }
            }
            br.close();
        } catch (Exception ignore) {}
        return map;
    }

    public static List<DiscoveredDevice> scanSubnet(String subnetPrefix) {
        if (subnetPrefix == null || subnetPrefix.isEmpty()) {
            subnetPrefix = "192.168.1";
        }

        final Map<String, Boolean> activeIps = Collections.synchronizedMap(new HashMap<String, Boolean>());
        ExecutorService pool = Executors.newFixedThreadPool(32);

        final int[] ports = {80, 443, 5555, 8080};

        for (int i = 1; i <= 254; i++) {
            final String targetIp = subnetPrefix + "." + i;
            pool.execute(new Runnable() {
                @Override
                public void run() {
                    for (int p : ports) {
                        try {
                            Socket s = new Socket();
                            s.connect(new InetSocketAddress(targetIp, p), 180);
                            s.close();
                            activeIps.put(targetIp, true);
                            break;
                        } catch (Exception ignore) {}
                    }
                }
            });
        }

        pool.shutdown();
        try {
            pool.awaitTermination(2500, TimeUnit.MILLISECONDS);
        } catch (Exception ignore) {}

        Map<String, String> arp = readArpTable();
        for (String ip : arp.keySet()) {
            activeIps.put(ip, true);
        }

        List<DiscoveredDevice> result = new ArrayList<>();
        List<String> sortedIps = new ArrayList<>(activeIps.keySet());
        Collections.sort(sortedIps);

        for (String ip : sortedIps) {
            String mac = arp.get(ip);
            if (mac == null) mac = "Active Device";
            String vendor = lookupVendor(mac);
            result.add(new DiscoveredDevice(ip, mac, vendor));
        }

        return result;
    }
}
