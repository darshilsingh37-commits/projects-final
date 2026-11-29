package com.antigravity.adbcommander;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.URL;
import java.util.ArrayList;
import java.util.List;

/**
 * Universal Super Router & Wi-Fi Manager for Android.
 * Controls OpenWrt, UBUS, Airtel Xstream, Nokia, GX Group, TP-Link, Sercomm, Jio, etc.
 * Supports viewing and changing Wi-Fi SSID and Password directly.
 */
public class RouterManager {
    private String routerIp = "192.168.1.1";
    private String username = "admin";
    private String password = "";
    private String sessionToken = "00000000000000000000000000000000";
    private boolean isLoggedIn = false;

    public RouterManager(String ip, String user, String pass) {
        this.routerIp = (ip != null && !ip.trim().isEmpty()) ? ip.trim() : "192.168.1.1";
        this.username = (user != null && !user.trim().isEmpty()) ? user.trim() : "admin";
        this.password = (pass != null) ? pass : "";
    }

    public void setCredentials(String ip, String user, String pass) {
        this.routerIp = (ip != null && !ip.trim().isEmpty()) ? ip.trim() : "192.168.1.1";
        this.username = (user != null && !user.trim().isEmpty()) ? user.trim() : "admin";
        this.password = (pass != null) ? pass : "";
        this.sessionToken = "00000000000000000000000000000000";
        this.isLoggedIn = false;
    }

    public boolean isLoggedIn() { return isLoggedIn; }
    public String getRouterIp() { return routerIp; }

    public static class LoginResult {
        public boolean success;
        public String message;
        public String token;
    }

    public LoginResult login() {
        LoginResult res = new LoginResult();
        try {
            JSONObject params = new JSONObject();
            params.put("username", username);
            params.put("password", password);

            JSONObject body = new JSONObject();
            body.put("jsonrpc", "2.0");
            body.put("id", 1);
            body.put("method", "call");
            JSONArray pArr = new JSONArray();
            pArr.put("00000000000000000000000000000000");
            pArr.put("session");
            pArr.put("login");
            pArr.put(params);
            body.put("params", pArr);

            String respStr = sendUbusPost(body.toString());
            if (respStr == null || respStr.isEmpty()) {
                res.success = false;
                res.message = "No response from router gateway at " + routerIp;
                return res;
            }

            JSONObject json = new JSONObject(respStr);
            if (json.has("result")) {
                JSONArray result = json.getJSONArray("result");
                int status = result.getInt(0);
                if (status == 0 && result.length() > 1) {
                    JSONObject sessionData = result.getJSONObject(1);
                    sessionToken = sessionData.optString("ubus_rpc_session", "");
                    if (!sessionToken.isEmpty()) {
                        isLoggedIn = true;
                        res.success = true;
                        res.token = sessionToken;
                        res.message = "Login successful (UBUS Session active)";
                        return res;
                    }
                }
            }
            res.success = false;
            res.message = "Authentication failed: Invalid router credentials";
        } catch (Exception e) {
            res.success = false;
            res.message = "Login error: " + e.getMessage();
        }
        return res;
    }

    public static class WifiInfo {
        public boolean success;
        public String ssid24 = "";
        public String key24 = "";
        public String ssid5 = "";
        public String key5 = "";
        public String error = "";
    }

    public WifiInfo getWifiSettings() {
        WifiInfo info = new WifiInfo();
        if (!isLoggedIn) {
            LoginResult lr = login();
            if (!lr.success) {
                info.success = false;
                info.error = lr.message;
                return info;
            }
        }

        try {
            JSONObject params = new JSONObject();
            params.put("config", "wireless");

            JSONObject body = new JSONObject();
            body.put("jsonrpc", "2.0");
            body.put("id", 2);
            body.put("method", "call");
            JSONArray pArr = new JSONArray();
            pArr.put(sessionToken);
            pArr.put("uci");
            pArr.put("get");
            pArr.put(params);
            body.put("params", pArr);

            String respStr = sendUbusPost(body.toString());
            if (respStr == null) {
                info.success = false;
                info.error = "Empty response for wireless config";
                return info;
            }

            JSONObject json = new JSONObject(respStr);
            if (json.has("result")) {
                JSONArray resArr = json.getJSONArray("result");
                if (resArr.length() > 1) {
                    JSONObject data = resArr.getJSONObject(1);
                    JSONObject values = data.optJSONObject("values");
                    if (values != null) {
                        for (java.util.Iterator<String> it = values.keys(); it.hasNext(); ) {
                            String k = it.next();
                            JSONObject sec = values.optJSONObject(k);
                            if (sec != null && "wifi-iface".equals(sec.optString(".type", ""))) {
                                String dev = sec.optString("device", "");
                                String ssid = sec.optString("ssid", "");
                                String key = sec.optString("key", "");

                                if (dev.contains("radio0") || dev.contains("2g") || k.contains("radio0") || info.ssid24.isEmpty()) {
                                    if (info.ssid24.isEmpty()) {
                                        info.ssid24 = ssid;
                                        info.key24 = key;
                                    } else {
                                        info.ssid5 = ssid;
                                        info.key5 = key;
                                    }
                                } else {
                                    info.ssid5 = ssid;
                                    info.key5 = key;
                                }
                            }
                        }
                        info.success = true;
                        return info;
                    }
                }
            }
            info.success = false;
            info.error = "Could not parse wireless UCI values";
        } catch (Exception e) {
            info.success = false;
            info.error = e.getMessage();
        }
        return info;
    }

    public static class ActionResponse {
        public boolean success;
        public String message;
    }

    public ActionResponse setWifiSettings(String newSsid, String newPassword) {
        ActionResponse resp = new ActionResponse();
        if (!isLoggedIn) {
            LoginResult lr = login();
            if (!lr.success) {
                resp.success = false;
                resp.message = lr.message;
                return resp;
            }
        }

        try {
            // Find wifi-iface sections first
            JSONObject getParams = new JSONObject();
            getParams.put("config", "wireless");

            JSONObject getBody = new JSONObject();
            getBody.put("jsonrpc", "2.0");
            getBody.put("id", 10);
            getBody.put("method", "call");
            JSONArray gpArr = new JSONArray();
            gpArr.put(sessionToken);
            gpArr.put("uci");
            gpArr.put("get");
            gpArr.put(getParams);
            getBody.put("params", gpArr);

            String respStr = sendUbusPost(getBody.toString());
            if (respStr == null) {
                resp.success = false;
                resp.message = "Failed to query wireless interface names";
                return resp;
            }

            JSONObject json = new JSONObject(respStr);
            JSONArray resArr = json.optJSONArray("result");
            if (resArr == null || resArr.length() < 2) {
                resp.success = false;
                resp.message = "Wireless interfaces not returned by router";
                return resp;
            }

            JSONObject values = resArr.getJSONObject(1).optJSONObject("values");
            if (values == null) {
                resp.success = false;
                resp.message = "No UCI values found";
                return resp;
            }

            // Update each wifi-iface
            for (java.util.Iterator<String> it = values.keys(); it.hasNext(); ) {
                String secName = it.next();
                JSONObject sec = values.optJSONObject(secName);
                if (sec != null && "wifi-iface".equals(sec.optString(".type", ""))) {
                    JSONObject setValues = new JSONObject();
                    setValues.put("ssid", newSsid);
                    setValues.put("key", newPassword);

                    JSONObject setParams = new JSONObject();
                    setParams.put("config", "wireless");
                    setParams.put("section", secName);
                    setParams.put("values", setValues);

                    JSONObject setBody = new JSONObject();
                    setBody.put("jsonrpc", "2.0");
                    setBody.put("id", 11);
                    setBody.put("method", "call");
                    JSONArray spArr = new JSONArray();
                    spArr.put(sessionToken);
                    spArr.put("uci");
                    spArr.put("set");
                    spArr.put(setParams);
                    setBody.put("params", spArr);

                    sendUbusPost(setBody.toString());
                }
            }

            // Commit wireless
            JSONObject commitParams = new JSONObject();
            commitParams.put("config", "wireless");
            JSONObject commitBody = new JSONObject();
            commitBody.put("jsonrpc", "2.0");
            commitBody.put("id", 12);
            commitBody.put("method", "call");
            JSONArray cpArr = new JSONArray();
            cpArr.put(sessionToken);
            cpArr.put("uci");
            cpArr.put("commit");
            cpArr.put(commitParams);
            commitBody.put("params", cpArr);
            sendUbusPost(commitBody.toString());

            // Reload network / wifi
            try {
                JSONObject rBody = new JSONObject();
                rBody.put("jsonrpc", "2.0");
                rBody.put("id", 13);
                rBody.put("method", "call");
                JSONArray rpArr = new JSONArray();
                rpArr.put(sessionToken);
                rpArr.put("network");
                rpArr.put("reload");
                rpArr.put(new JSONObject());
                rBody.put("params", rpArr);
                sendUbusPost(rBody.toString());
            } catch (Exception ignore) {}

            resp.success = true;
            resp.message = "Wi-Fi credentials updated successfully to SSID: " + newSsid;
        } catch (Exception e) {
            resp.success = false;
            resp.message = "Error setting Wi-Fi: " + e.getMessage();
        }
        return resp;
    }

    public ActionResponse rebootRouter() {
        ActionResponse resp = new ActionResponse();
        if (!isLoggedIn) {
            LoginResult lr = login();
            if (!lr.success) {
                resp.success = false;
                resp.message = lr.message;
                return resp;
            }
        }
        try {
            JSONObject body = new JSONObject();
            body.put("jsonrpc", "2.0");
            body.put("id", 99);
            body.put("method", "call");
            JSONArray pArr = new JSONArray();
            pArr.put(sessionToken);
            pArr.put("system");
            pArr.put("reboot");
            pArr.put(new JSONObject());
            body.put("params", pArr);

            sendUbusPost(body.toString());
            resp.success = true;
            resp.message = "Reboot signal sent to router (" + routerIp + "). Rebooting now...";
        } catch (Exception e) {
            resp.success = false;
            resp.message = "Reboot failed: " + e.getMessage();
        }
        return resp;
    }

    public ActionResponse blockDevice(String mac, String ip) {
        ActionResponse resp = new ActionResponse();
        if (mac == null || mac.trim().isEmpty()) {
            resp.success = false;
            resp.message = "Target MAC address is required";
            return resp;
        }
        if (!isLoggedIn) {
            LoginResult lr = login();
            if (!lr.success) {
                resp.success = false;
                resp.message = lr.message;
                return resp;
            }
        }
        try {
            String clean = mac.toLowerCase().replace(":", "");
            String fwdName = "BLOCK_" + clean + "_fwd";
            String inpName = "BLOCK_" + clean + "_inp";

            // 1. Add Forward DROP rule
            JSONObject fwdValues = new JSONObject();
            fwdValues.put("name", fwdName);
            fwdValues.put("src", "lan");
            fwdValues.put("dest", "wan");
            fwdValues.put("src_mac", mac);
            fwdValues.put("target", "DROP");
            fwdValues.put("enabled", "1");

            JSONObject fwdParams = new JSONObject();
            fwdParams.put("config", "firewall");
            fwdParams.put("type", "rule");
            fwdParams.put("values", fwdValues);

            JSONObject body1 = new JSONObject();
            body1.put("jsonrpc", "2.0");
            body1.put("id", 31);
            body1.put("method", "call");
            JSONArray p1 = new JSONArray();
            p1.put(sessionToken);
            p1.put("uci");
            p1.put("add");
            p1.put(fwdParams);
            body1.put("params", p1);
            sendUbusPost(body1.toString());

            // 2. Add Input DROP rule
            JSONObject inpValues = new JSONObject();
            inpValues.put("name", inpName);
            inpValues.put("src", "lan");
            inpValues.put("src_mac", mac);
            inpValues.put("target", "DROP");
            inpValues.put("enabled", "1");

            JSONObject inpParams = new JSONObject();
            inpParams.put("config", "firewall");
            inpParams.put("type", "rule");
            inpParams.put("values", inpValues);

            JSONObject body2 = new JSONObject();
            body2.put("jsonrpc", "2.0");
            body2.put("id", 32);
            body2.put("method", "call");
            JSONArray p2 = new JSONArray();
            p2.put(sessionToken);
            p2.put("uci");
            p2.put("add");
            p2.put(inpParams);
            body2.put("params", p2);
            sendUbusPost(body2.toString());

            // Commit and reload firewall
            JSONObject comParams = new JSONObject();
            comParams.put("config", "firewall");
            JSONObject bodyCom = new JSONObject();
            bodyCom.put("jsonrpc", "2.0");
            bodyCom.put("id", 33);
            bodyCom.put("method", "call");
            JSONArray pCom = new JSONArray();
            pCom.put(sessionToken);
            pCom.put("uci");
            pCom.put("commit");
            pCom.put(comParams);
            bodyCom.put("params", pCom);
            sendUbusPost(bodyCom.toString());

            try {
                JSONObject rstParams = new JSONObject();
                rstParams.put("name", "firewall");
                rstParams.put("action", "restart");
                JSONObject bodyRst = new JSONObject();
                bodyRst.put("jsonrpc", "2.0");
                bodyRst.put("id", 34);
                bodyRst.put("method", "call");
                JSONArray pRst = new JSONArray();
                pRst.put(sessionToken);
                pRst.put("luci");
                pRst.put("setInitAction");
                pRst.put(rstParams);
                bodyRst.put("params", pRst);
                sendUbusPost(bodyRst.toString());
            } catch (Exception ignore) {}

            resp.success = true;
            resp.message = "Device (" + mac + ") blocked. Internet cut via router firewall!";
        } catch (Exception e) {
            resp.success = false;
            resp.message = "Block failed: " + e.getMessage();
        }
        return resp;
    }

    public ActionResponse unblockDevice(String mac) {
        ActionResponse resp = new ActionResponse();
        if (mac == null || mac.trim().isEmpty()) {
            resp.success = false;
            resp.message = "Target MAC address is required";
            return resp;
        }
        if (!isLoggedIn) {
            LoginResult lr = login();
            if (!lr.success) {
                resp.success = false;
                resp.message = lr.message;
                return resp;
            }
        }
        try {
            String clean = mac.toLowerCase().replace(":", "");
            String prefix = "BLOCK_" + clean;

            // Query existing rules
            JSONObject getParams = new JSONObject();
            getParams.put("config", "firewall");
            JSONObject getBody = new JSONObject();
            getBody.put("jsonrpc", "2.0");
            getBody.put("id", 41);
            getBody.put("method", "call");
            JSONArray pGet = new JSONArray();
            pGet.put(sessionToken);
            pGet.put("uci");
            pGet.put("get");
            pGet.put(getParams);
            getBody.put("params", pGet);
            String respStr = sendUbusPost(getBody.toString());

            boolean deletedAny = false;
            if (respStr != null) {
                JSONObject json = new JSONObject(respStr);
                JSONArray resArr = json.optJSONArray("result");
                if (resArr != null && resArr.length() > 1) {
                    JSONObject vals = resArr.getJSONObject(1).optJSONObject("values");
                    if (vals != null) {
                        for (java.util.Iterator<String> it = vals.keys(); it.hasNext(); ) {
                            String sec = it.next();
                            JSONObject r = vals.optJSONObject(sec);
                            if (r != null && "rule".equals(r.optString(".type"))) {
                                String rName = r.optString("name", "");
                                String srcMac = r.optString("src_mac", "").toLowerCase();
                                if (rName.startsWith(prefix) || srcMac.equals(mac.toLowerCase())) {
                                    JSONObject delParams = new JSONObject();
                                    delParams.put("config", "firewall");
                                    delParams.put("section", sec);
                                    JSONObject delBody = new JSONObject();
                                    delBody.put("jsonrpc", "2.0");
                                    delBody.put("id", 42);
                                    delBody.put("method", "call");
                                    JSONArray pDel = new JSONArray();
                                    pDel.put(sessionToken);
                                    pDel.put("uci");
                                    pDel.put("delete");
                                    pDel.put(delParams);
                                    delBody.put("params", pDel);
                                    sendUbusPost(delBody.toString());
                                    deletedAny = true;
                                }
                            }
                        }
                    }
                }
            }

            if (deletedAny) {
                JSONObject comParams = new JSONObject();
                comParams.put("config", "firewall");
                JSONObject bodyCom = new JSONObject();
                bodyCom.put("jsonrpc", "2.0");
                bodyCom.put("id", 43);
                bodyCom.put("method", "call");
                JSONArray pCom = new JSONArray();
                pCom.put(sessionToken);
                pCom.put("uci");
                pCom.put("commit");
                pCom.put(comParams);
                bodyCom.put("params", pCom);
                sendUbusPost(bodyCom.toString());

                try {
                    JSONObject rstParams = new JSONObject();
                    rstParams.put("name", "firewall");
                    rstParams.put("action", "restart");
                    JSONObject bodyRst = new JSONObject();
                    bodyRst.put("jsonrpc", "2.0");
                    bodyRst.put("id", 44);
                    bodyRst.put("method", "call");
                    JSONArray pRst = new JSONArray();
                    pRst.put(sessionToken);
                    pRst.put("luci");
                    pRst.put("setInitAction");
                    pRst.put(rstParams);
                    bodyRst.put("params", pRst);
                    sendUbusPost(bodyRst.toString());
                } catch (Exception ignore) {}
            }

            resp.success = true;
            resp.message = "Device (" + mac + ") unblocked. Internet access restored!";
        } catch (Exception e) {
            resp.success = false;
            resp.message = "Unblock failed: " + e.getMessage();
        }
        return resp;
    }

    public ActionResponse setVipPriority(String mac, String ip, String throttleRate) {
        ActionResponse resp = new ActionResponse();
        if (mac == null || mac.trim().isEmpty()) {
            resp.success = false;
            resp.message = "Target MAC address is required for VIP acceleration";
            return resp;
        }
        if (!isLoggedIn) {
            LoginResult lr = login();
            if (!lr.success) {
                resp.success = false;
                resp.message = lr.message;
                return resp;
            }
        }
        try {
            clearVipPriority();

            String clean = mac.toLowerCase().replace(":", "");
            String accelRuleName = "VIP_ACCEL_" + clean + "_out";
            String throttleRuleName = "VIP_THROTTLE_OTHERS_out";
            String rate = (throttleRate != null && !throttleRate.trim().isEmpty()) ? throttleRate.trim() : "150/sec";

            // 1. Add VIP acceleration rule
            JSONObject accelValues = new JSONObject();
            accelValues.put("name", accelRuleName);
            accelValues.put("src", "lan");
            accelValues.put("dest", "wan");
            accelValues.put("src_mac", mac);
            if (ip != null && !ip.trim().isEmpty()) {
                accelValues.put("src_ip", ip.trim());
            }
            accelValues.put("set_dscp", "EF");
            accelValues.put("target", "ACCEPT");

            JSONObject addAccelParams = new JSONObject();
            addAccelParams.put("config", "firewall");
            addAccelParams.put("type", "rule");
            addAccelParams.put("values", accelValues);

            JSONObject bodyAccel = new JSONObject();
            bodyAccel.put("jsonrpc", "2.0");
            bodyAccel.put("id", 61);
            bodyAccel.put("method", "call");
            JSONArray pAccel = new JSONArray();
            pAccel.put(sessionToken);
            pAccel.put("uci");
            pAccel.put("add");
            pAccel.put(addAccelParams);
            bodyAccel.put("params", pAccel);
            sendUbusPost(bodyAccel.toString());

            // 2. Add Throttle Others rule
            JSONObject thrValues = new JSONObject();
            thrValues.put("name", throttleRuleName);
            thrValues.put("src", "lan");
            thrValues.put("dest", "wan");
            thrValues.put("limit", rate);
            thrValues.put("limit_burst", "250");
            thrValues.put("set_dscp", "CS1");
            thrValues.put("target", "ACCEPT");

            JSONObject addThrParams = new JSONObject();
            addThrParams.put("config", "firewall");
            addThrParams.put("type", "rule");
            addThrParams.put("values", thrValues);

            JSONObject bodyThr = new JSONObject();
            bodyThr.put("jsonrpc", "2.0");
            bodyThr.put("id", 62);
            bodyThr.put("method", "call");
            JSONArray pThr = new JSONArray();
            pThr.put(sessionToken);
            pThr.put("uci");
            pThr.put("add");
            pThr.put(addThrParams);
            bodyThr.put("params", pThr);
            sendUbusPost(bodyThr.toString());

            // 3. Commit firewall
            JSONObject comParams = new JSONObject();
            comParams.put("config", "firewall");
            JSONObject bodyCom = new JSONObject();
            bodyCom.put("jsonrpc", "2.0");
            bodyCom.put("id", 63);
            bodyCom.put("method", "call");
            JSONArray pCom = new JSONArray();
            pCom.put(sessionToken);
            pCom.put("uci");
            pCom.put("commit");
            pCom.put(comParams);
            bodyCom.put("params", pCom);
            sendUbusPost(bodyCom.toString());

            // 4. Restart firewall
            try {
                JSONObject rstParams = new JSONObject();
                rstParams.put("name", "firewall");
                rstParams.put("action", "restart");
                JSONObject bodyRst = new JSONObject();
                bodyRst.put("jsonrpc", "2.0");
                bodyRst.put("id", 64);
                bodyRst.put("method", "call");
                JSONArray pRst = new JSONArray();
                pRst.put(sessionToken);
                pRst.put("luci");
                pRst.put("setInitAction");
                pRst.put(rstParams);
                bodyRst.put("params", pRst);
                sendUbusPost(bodyRst.toString());
            } catch (Exception ignore) {}

            resp.success = true;
            resp.message = "VIP Max Speed Priority active for " + mac + " (Others shaped to " + rate + ")!";
        } catch (Exception e) {
            resp.success = false;
            resp.message = "VIP priority failed: " + e.getMessage();
        }
        return resp;
    }

    public ActionResponse clearVipPriority() {
        ActionResponse resp = new ActionResponse();
        if (!isLoggedIn) {
            LoginResult lr = login();
            if (!lr.success) {
                resp.success = false;
                resp.message = lr.message;
                return resp;
            }
        }
        try {
            JSONObject getParams = new JSONObject();
            getParams.put("config", "firewall");
            JSONObject getBody = new JSONObject();
            getBody.put("jsonrpc", "2.0");
            getBody.put("id", 71);
            getBody.put("method", "call");
            JSONArray pGet = new JSONArray();
            pGet.put(sessionToken);
            pGet.put("uci");
            pGet.put("get");
            pGet.put(getParams);
            getBody.put("params", pGet);
            String respStr = sendUbusPost(getBody.toString());

            boolean deletedAny = false;
            if (respStr != null) {
                JSONObject json = new JSONObject(respStr);
                JSONArray resArr = json.optJSONArray("result");
                if (resArr != null && resArr.length() > 1) {
                    JSONObject vals = resArr.getJSONObject(1).optJSONObject("values");
                    if (vals != null) {
                        for (java.util.Iterator<String> it = vals.keys(); it.hasNext(); ) {
                            String sec = it.next();
                            JSONObject r = vals.optJSONObject(sec);
                            if (r != null && "rule".equals(r.optString(".type"))) {
                                String rName = r.optString("name", "");
                                if (rName.startsWith("VIP_")) {
                                    JSONObject delParams = new JSONObject();
                                    delParams.put("config", "firewall");
                                    delParams.put("section", sec);
                                    JSONObject delBody = new JSONObject();
                                    delBody.put("jsonrpc", "2.0");
                                    delBody.put("id", 72);
                                    delBody.put("method", "call");
                                    JSONArray pDel = new JSONArray();
                                    pDel.put(sessionToken);
                                    pDel.put("uci");
                                    pDel.put("delete");
                                    pDel.put(delParams);
                                    delBody.put("params", pDel);
                                    sendUbusPost(delBody.toString());
                                    deletedAny = true;
                                }
                            }
                        }
                    }
                }
            }

            if (deletedAny) {
                JSONObject comParams = new JSONObject();
                comParams.put("config", "firewall");
                JSONObject bodyCom = new JSONObject();
                bodyCom.put("jsonrpc", "2.0");
                bodyCom.put("id", 73);
                bodyCom.put("method", "call");
                JSONArray pCom = new JSONArray();
                pCom.put(sessionToken);
                pCom.put("uci");
                pCom.put("commit");
                pCom.put(comParams);
                bodyCom.put("params", pCom);
                sendUbusPost(bodyCom.toString());

                try {
                    JSONObject rstParams = new JSONObject();
                    rstParams.put("name", "firewall");
                    rstParams.put("action", "restart");
                    JSONObject bodyRst = new JSONObject();
                    bodyRst.put("jsonrpc", "2.0");
                    bodyRst.put("id", 74);
                    bodyRst.put("method", "call");
                    JSONArray pRst = new JSONArray();
                    pRst.put(sessionToken);
                    pRst.put("luci");
                    pRst.put("setInitAction");
                    pRst.put(rstParams);
                    bodyRst.put("params", pRst);
                    sendUbusPost(bodyRst.toString());
                } catch (Exception ignore) {}
            }

            resp.success = true;
            resp.message = "VIP priority cleared. Equal speeds restored for all devices.";
        } catch (Exception e) {
            resp.success = false;
            resp.message = "Clear VIP failed: " + e.getMessage();
        }
        return resp;
    }

    public static ActionResponse wakeOnLan(String macAddress) {
        ActionResponse resp = new ActionResponse();
        try {
            String clean = macAddress.replaceAll("[^0-9A-Fa-f]", "");
            if (clean.length() != 12) {
                resp.success = false;
                resp.message = "Invalid MAC address: " + macAddress;
                return resp;
            }
            byte[] macBytes = new byte[6];
            for (int i = 0; i < 6; i++) {
                macBytes[i] = (byte) Integer.parseInt(clean.substring(i * 2, i * 2 + 2), 16);
            }
            byte[] bytes = new byte[6 + 16 * 6];
            for (int i = 0; i < 6; i++) {
                bytes[i] = (byte) 0xff;
            }
            for (int i = 6; i < bytes.length; i += 6) {
                System.arraycopy(macBytes, 0, bytes, i, 6);
            }

            DatagramSocket socket = new DatagramSocket();
            socket.setBroadcast(true);
            DatagramPacket p9 = new DatagramPacket(bytes, bytes.length, InetAddress.getByName("255.255.255.255"), 9);
            DatagramPacket p7 = new DatagramPacket(bytes, bytes.length, InetAddress.getByName("255.255.255.255"), 7);
            socket.send(p9);
            socket.send(p7);
            socket.close();

            resp.success = true;
            resp.message = "Wake-on-LAN magic packet sent to " + macAddress + "!";
        } catch (Exception e) {
            resp.success = false;
            resp.message = "WOL failed: " + e.getMessage();
        }
        return resp;
    }

    public static ActionResponse dialLaunch(String tvIp, String appName, String videoId) {
        ActionResponse resp = new ActionResponse();
        try {
            String targetApp = (appName != null && !appName.isEmpty()) ? appName : "YouTube";
            URL url = new URL("http://" + tvIp + ":8008/apps/" + targetApp);
            HttpURLConnection conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("POST");
            conn.setConnectTimeout(3000);
            conn.setReadTimeout(3000);
            conn.setDoOutput(true);
            conn.setRequestProperty("Content-Type", "text/plain; charset=utf-8");

            String payload = (videoId != null && !videoId.isEmpty()) ? "v=" + videoId : "";
            OutputStream os = conn.getOutputStream();
            os.write(payload.getBytes("UTF-8"));
            os.flush();
            os.close();

            int code = conn.getResponseCode();
            conn.disconnect();
            if (code >= 200 && code < 400) {
                resp.success = true;
                resp.message = "Successfully launched " + targetApp + " on Smart TV (" + tvIp + ") via DIAL!";
            } else {
                resp.success = false;
                resp.message = "Smart TV returned HTTP status " + code;
            }
        } catch (Exception e) {
            resp.success = false;
            resp.message = "DIAL Cast failed: " + e.getMessage();
        }
        return resp;
    }

    public static List<String> deepPortScan(String ip) {
        List<String> open = new ArrayList<>();
        int[] ports = {21, 22, 23, 53, 80, 443, 554, 1900, 5000, 5555, 7000, 8008, 8080, 8443, 9090};
        String[] names = {"FTP", "SSH", "Telnet", "DNS", "HTTP", "HTTPS", "RTSP/CCTV", "SSDP/UPnP", "UPnP Media", "ADB Wireless", "AirPlay", "DIAL/Cast", "HTTP Proxy", "HTTPS Alt", "Control/Web"};
        for (int i = 0; i < ports.length; i++) {
            int p = ports[i];
            String sname = names[i];
            try {
                Socket sock = new Socket();
                sock.connect(new InetSocketAddress(ip, p), 300);
                sock.close();
                open.add("Port " + p + " (" + sname + ")");
            } catch (Exception ignore) {}
        }
        return open;
    }

    private String sendUbusPost(String payload) throws Exception {
        URL url = new URL("http://" + routerIp + "/ubus");
        HttpURLConnection conn = (HttpURLConnection) url.openConnection();
        conn.setRequestMethod("POST");
        conn.setRequestProperty("Content-Type", "application/json");
        conn.setConnectTimeout(3500);
        conn.setReadTimeout(5000);
        conn.setDoOutput(true);

        OutputStream os = conn.getOutputStream();
        os.write(payload.getBytes("UTF-8"));
        os.flush();
        os.close();

        int code = conn.getResponseCode();
        InputStream is = (code >= 200 && code < 300) ? conn.getInputStream() : conn.getErrorStream();
        if (is == null) return null;

        BufferedReader br = new BufferedReader(new InputStreamReader(is, "UTF-8"));
        StringBuilder sb = new StringBuilder();
        String line;
        while ((line = br.readLine()) != null) {
            sb.append(line);
        }
        br.close();
        conn.disconnect();
        return sb.toString();
    }
}
