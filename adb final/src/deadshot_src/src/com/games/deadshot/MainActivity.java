package com.games.deadshot;

import android.app.Activity;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.util.Log;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.webkit.ConsoleMessage;
import android.webkit.CookieManager;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class MainActivity extends Activity {
    private static final String TAG = "DeadshotApp";
    private static final String DESKTOP_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36";
    private WebView webView;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        // Hardware acceleration flags
        getWindow().addFlags(
            WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED
            | WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
        );

        setContentView(R.layout.activity_main);
        hideSystemUI();

        webView = findViewById(R.id.webview);
        webView.setBackgroundColor(Color.BLACK);

        // LAYER_TYPE_NONE enables direct GPU hardware surface presentation
        webView.setLayerType(View.LAYER_TYPE_NONE, null);

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.KITKAT) {
            WebView.setWebContentsDebuggingEnabled(true);
        }

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(true);
        settings.setUseWideViewPort(true);
        settings.setLoadWithOverviewMode(true);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);
        settings.setUserAgentString(DESKTOP_UA);

        try {
            CookieManager.getInstance().setAcceptCookie(true);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
                CookieManager.getInstance().setAcceptThirdPartyCookies(webView, true);
            }
        } catch (Exception ignored) {
        }

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage consoleMessage) {
                Log.d("DeadshotJS", consoleMessage.message() + " [" + consoleMessage.sourceId() + ":" + consoleMessage.lineNumber() + "]");
                return true;
            }
        });

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageStarted(WebView view, String url, Bitmap favicon) {
                super.onPageStarted(view, url, favicon);
                injectOptimization(view);
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                super.onPageFinished(view, url);
                injectOptimization(view);
                Log.d(TAG, "Page loaded successfully: " + url);
            }

            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                if (request != null && request.getUrl() != null) {
                    String url = request.getUrl().toString();
                    if (url.equals("https://deadshot.io/") || url.equals("https://deadshot.io/index.html")) {
                        try {
                            HttpURLConnection conn = (HttpURLConnection) new URL(url).openConnection();
                            conn.setRequestMethod(request.getMethod() != null ? request.getMethod() : "GET");
                            conn.setRequestProperty("User-Agent", DESKTOP_UA);
                            conn.setRequestProperty("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8");

                            Map<String, String> reqHeaders = request.getRequestHeaders();
                            if (reqHeaders != null) {
                                for (Map.Entry<String, String> entry : reqHeaders.entrySet()) {
                                    conn.setRequestProperty(entry.getKey(), entry.getValue());
                                }
                            }

                            String cookies = CookieManager.getInstance().getCookie(url);
                            if (cookies != null && !cookies.isEmpty()) {
                                conn.setRequestProperty("Cookie", cookies);
                            }

                            conn.setConnectTimeout(10000);
                            conn.setReadTimeout(15000);
                            conn.setInstanceFollowRedirects(true);

                            Map<String, List<String>> headerFields = conn.getHeaderFields();
                            if (headerFields != null) {
                                List<String> setCookies = headerFields.get("Set-Cookie");
                                if (setCookies != null) {
                                    for (String sc : setCookies) {
                                        CookieManager.getInstance().setCookie(url, sc);
                                    }
                                }
                            }

                            BufferedReader reader = new BufferedReader(new InputStreamReader(conn.getInputStream(), "UTF-8"));
                            StringBuilder sb = new StringBuilder();
                            String line;
                            while ((line = reader.readLine()) != null) {
                                sb.append(line).append("\n");
                            }
                            reader.close();

                            String html = sb.toString();
                            String injection = "<script>\n" +
                                "(function() {\n" +
                                "  console.log('[DeadshotFix] Initializing Mali-450 WebGL 1.0 redirect & performance...');\n" +
                                "  try { delete window.WebGL2RenderingContext; } catch(e) {}\n" +
                                "  window.WebGL2RenderingContext = undefined;\n" +
                                "  function patchCanvas(proto) {\n" +
                                "    if (!proto || !proto.getContext) return;\n" +
                                "    var orig = proto.getContext;\n" +
                                "    proto.getContext = function(type, attrs) {\n" +
                                "      if (type === 'webgl2') {\n" +
                                "        console.log('[DeadshotFix] Redirecting webgl2 to webgl1 to avoid ES3 crash');\n" +
                                "        type = 'webgl';\n" +
                                "      }\n" +
                                "      if (type === 'webgl' || type === 'experimental-webgl') {\n" +
                                "        attrs = attrs || {};\n" +
                                "        attrs.antialias = false;\n" +
                                "        attrs.powerPreference = 'high-performance';\n" +
                                "        attrs.preserveDrawingBuffer = false;\n" +
                                "        attrs.desynchronized = true;\n" +
                                "        attrs.stencil = false;\n" +
                                "      }\n" +
                                "      return orig.call(this, type, attrs);\n" +
                                "    };\n" +
                                "  }\n" +
                                "  patchCanvas(HTMLCanvasElement.prototype);\n" +
                                "  if (typeof OffscreenCanvas !== 'undefined') patchCanvas(OffscreenCanvas.prototype);\n" +
                                "  try {\n" +
                                "    Object.defineProperty(window, 'devicePixelRatio', { get: function() { return 1.0; } });\n" +
                                "  } catch(e) {}\n" +
                                "  window.addEventListener('click', function() {\n" +
                                "    try {\n" +
                                "      if (document.body && document.body.requestPointerLock) {\n" +
                                "        var p = document.body.requestPointerLock();\n" +
                                "        if (p && p.catch) p.catch(function(){});\n" +
                                "      }\n" +
                                "    } catch(e) {}\n" +
                                "  });\n" +
                                "})();\n" +
                                "</script>\n";

                            int headIdx = html.indexOf("<head>");
                            if (headIdx != -1) {
                                html = html.substring(0, headIdx + 6) + injection + html.substring(headIdx + 6);
                            }

                            ByteArrayInputStream bais = new ByteArrayInputStream(html.getBytes("UTF-8"));
                            WebResourceResponse response = new WebResourceResponse("text/html", "UTF-8", bais);
                            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
                                Map<String, String> resHeaders = new HashMap<>();
                                resHeaders.put("Access-Control-Allow-Origin", "*");
                                response.setResponseHeaders(resHeaders);
                            }
                            return response;
                        } catch (Exception e) {
                            Log.e(TAG, "Error intercepting deadshot.io HTML: " + e.getMessage());
                        }
                    }
                }
                return super.shouldInterceptRequest(view, request);
            }
        });

        webView.setFocusable(true);
        webView.setFocusableInTouchMode(true);
        webView.requestFocus();

        webView.setOnTouchListener(new View.OnTouchListener() {
            @Override
            public boolean onTouch(View v, MotionEvent event) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    if (!webView.hasPointerCapture()) {
                        webView.requestPointerCapture();
                    }
                }
                return false;
            }
        });

        webView.loadUrl("https://deadshot.io/");
    }

    private void injectOptimization(WebView view) {
        if (view == null) return;
        String js = "(function() {" +
            "  if (window.__deadshotOptimized) return;" +
            "  window.__deadshotOptimized = true;" +
            "  try { delete window.WebGL2RenderingContext; } catch(e) {}" +
            "  window.WebGL2RenderingContext = undefined;" +
            "  function patchCanvas(proto) {" +
            "    if (!proto || !proto.getContext) return;" +
            "    var orig = proto.getContext;" +
            "    proto.getContext = function(type, attrs) {" +
            "      if (type === 'webgl2') type = 'webgl';" +
            "      if (type === 'webgl' || type === 'experimental-webgl') {" +
            "        attrs = attrs || {};" +
            "        attrs.antialias = false;" +
            "        attrs.powerPreference = 'high-performance';" +
            "        attrs.preserveDrawingBuffer = false;" +
            "        attrs.desynchronized = true;" +
            "        attrs.stencil = false;" +
            "      }" +
            "      return orig.call(this, type, attrs);" +
            "    };" +
            "  }" +
            "  patchCanvas(HTMLCanvasElement.prototype);" +
            "  if (typeof OffscreenCanvas !== 'undefined') patchCanvas(OffscreenCanvas.prototype);" +
            "  try {" +
            "    Object.defineProperty(window, 'devicePixelRatio', { get: function() { return 1.0; } });" +
            "  } catch(e) {}" +
            "  window.addEventListener('click', function() {" +
            "    try {" +
            "      if (document.body && document.body.requestPointerLock) {" +
            "        var p = document.body.requestPointerLock();" +
            "        if (p && p.catch) p.catch(function(){});" +
            "      }" +
            "    } catch(e) {}" +
            "  });" +
            "})();";

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.KITKAT) {
            view.evaluateJavascript(js, null);
        } else {
            view.loadUrl("javascript:" + js);
        }
    }

    private void hideSystemUI() {
        View decorView = getWindow().getDecorView();
        decorView.setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
            | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
            | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
            | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
            | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
            | View.SYSTEM_UI_FLAG_FULLSCREEN
        );
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {
            hideSystemUI();
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && webView != null) {
                webView.requestPointerCapture();
            }
        }
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        // Prevent Right Mouse Button (mapped to BACK) from closing the game!
        if (event.getKeyCode() == KeyEvent.KEYCODE_BACK) {
            if ((event.getSource() & InputDevice.SOURCE_MOUSE) == InputDevice.SOURCE_MOUSE) {
                // Right mouse click (ADS Aim Down Sights)
                return true;
            }
        }
        return super.dispatchKeyEvent(event);
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK || keyCode == KeyEvent.KEYCODE_ESCAPE) {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && webView != null && webView.hasPointerCapture()) {
                webView.releasePointerCapture();
                return true;
            }
            if (webView != null && webView.canGoBack()) {
                webView.goBack();
                return true;
            }
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    protected void onPause() {
        super.onPause();
        if (webView != null) {
            webView.onPause();
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (webView != null) {
            webView.onResume();
        }
        hideSystemUI();
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        if (webView != null) {
            webView.destroy();
        }
    }
}
