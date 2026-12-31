package tw.local.ainewsradio;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.PowerManager;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONArray;
import org.json.JSONObject;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.UUID;

import javax.xml.parsers.DocumentBuilderFactory;

public class MainActivity extends Activity implements TextToSpeech.OnInitListener {
    private WebView webView;
    private PowerManager.WakeLock wakeLock;
    private TextToSpeech tts;
    private boolean ttsReady = false;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        PowerManager pm = (PowerManager) getSystemService(POWER_SERVICE);
        if (pm != null) {
            wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "AINewsRadio:AudioLock");
            wakeLock.acquire(60 * 60 * 1000L);
        }

        tts = new TextToSpeech(this, this);
        tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
            @Override
            public void onStart(String utteranceId) {}

            @Override
            public void onDone(String utteranceId) {
                mainHandler.post(() -> {
                    if (webView != null) {
                        webView.evaluateJavascript(
                                "window.__onNativeTtsDone && window.__onNativeTtsDone(" + JSONObject.quote(utteranceId) + ");",
                                null
                        );
                    }
                });
            }

            @Override
            public void onError(String utteranceId) {
                mainHandler.post(() -> {
                    if (webView != null) {
                        webView.evaluateJavascript(
                                "window.__onNativeTtsDone && window.__onNativeTtsDone(" + JSONObject.quote(utteranceId) + ");",
                                null
                        );
                    }
                });
            }
        });

        webView = new WebView(this);
        WebSettings s = webView.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowFileAccessFromFileURLs(true);
        s.setAllowUniversalAccessFromFileURLs(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);

        webView.addJavascriptInterface(new AndroidBridge(), "AndroidBridge");
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (uri != null && ("http".equals(uri.getScheme()) || "https".equals(uri.getScheme()))) {
                    startActivity(new Intent(Intent.ACTION_VIEW, uri));
                    return true;
                }
                return false;
            }
        });

        setContentView(webView);
        webView.loadUrl("file:///android_asset/index.html");
    }

    @Override
    public void onInit(int status) {
        if (status == TextToSpeech.SUCCESS) {
            int res = tts.setLanguage(Locale.TAIWAN);
            if (res == TextToSpeech.LANG_MISSING_DATA || res == TextToSpeech.LANG_NOT_SUPPORTED) {
                tts.setLanguage(Locale.TRADITIONAL_CHINESE);
            }
            ttsReady = true;
        }
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        if (tts != null) {
            tts.stop();
            tts.shutdown();
        }
        if (wakeLock != null && wakeLock.isHeld()) {
            wakeLock.release();
        }
        if (webView != null) {
            webView.destroy();
        }
        super.onDestroy();
    }

    public class AndroidBridge {
        @JavascriptInterface
        public String loadAssetJson(String filename) {
            try (InputStream is = getAssets().open(filename)) {
                java.io.ByteArrayOutputStream bos = new java.io.ByteArrayOutputStream();
                byte[] buf = new byte[4096];
                int n;
                while ((n = is.read(buf)) != -1) {
                    bos.write(buf, 0, n);
                }
                return bos.toString("UTF-8");
            } catch (Exception e) {
                return "";
            }
        }

        @JavascriptInterface
        public boolean hasNativeTts() {
            return true;
        }

        @JavascriptInterface
        public String speak(String text, float rate) {
            String uttId = UUID.randomUUID().toString();
            if (tts != null && ttsReady && text != null && !text.trim().isEmpty()) {
                float safeRate = Math.max(0.5f, Math.min(2.0f, rate));
                tts.setSpeechRate(safeRate);
                tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, uttId);
                return uttId;
            }
            return "";
        }

        @JavascriptInterface
        public void stopSpeak() {
            if (tts != null) {
                tts.stop();
            }
        }

        @JavascriptInterface
        public String fetchLiveNews() {
            try {
                JSONArray items = new JSONArray();
                String aiQuery = URLEncoder.encode("AI 人工智慧 OR OpenAI OR Gemini OR Claude OR 輝達 when:2d", "UTF-8");
                String aiUrl = "https://news.google.com/rss/search?q=" + aiQuery + "&hl=zh-TW&gl=TW&ceid=TW:zh-Hant";
                String twUrl = "https://news.google.com/rss?hl=zh-TW&gl=TW&ceid=TW:zh-Hant";

                fetchRss(aiUrl, "ai", "AI 焦點", 8, items);
                fetchRss(twUrl, "tw", "台灣焦點", 8, items);

                String now = new SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.TAIWAN).format(new Date());
                String edition = new SimpleDateFormat("yyyy年MM月dd日 HH:mm", Locale.TAIWAN).format(new Date()) + " 手機即時版";
                JSONObject out = new JSONObject();
                out.put("updated_at", now);
                out.put("edition", edition);
                out.put("source_mode", "android_rss");
                out.put("items", items);
                return out.toString();
            } catch (Exception e) {
                try {
                    JSONObject err = new JSONObject();
                    err.put("error", e.getMessage());
                    return err.toString();
                } catch (Exception ignored) {
                    return "{\"error\":\"fetch_failed\"}";
                }
            }
        }

        private void fetchRss(String urlStr, String category, String tag, int limit, JSONArray out) throws Exception {
            HttpURLConnection conn = (HttpURLConnection) new URL(urlStr).openConnection();
            conn.setRequestProperty("User-Agent", "Mozilla/5.0 Android NewsRadio/1.1");
            conn.setConnectTimeout(12000);
            conn.setReadTimeout(12000);
            try (InputStream is = conn.getInputStream()) {
                Document doc = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(is);
                NodeList nodes = doc.getElementsByTagName("item");
                Set<String> seen = new HashSet<>();
                int seq = 1;
                for (int i = 0; i < nodes.getLength() && seq <= limit; i++) {
                    Element el = (Element) nodes.item(i);
                    String rawTitle = getText(el, "title");
                    String source = getText(el, "source");
                    String link = getText(el, "link");
                    String title = rawTitle;
                    int idx = rawTitle.lastIndexOf(" - ");
                    if (idx > 0 && rawTitle.length() - idx < 28) {
                        title = rawTitle.substring(0, idx).trim();
                        if (source.isEmpty()) source = rawTitle.substring(idx + 3).trim();
                    }
                    if (title.isEmpty() || !seen.add(title)) continue;

                    String catLabel = "ai".equals(category) ? "AI 焦點" : "台灣重點";
                    String script = "第 " + seq + " 則" + catLabel + "。" + title + "。" + (source.isEmpty() ? "" : "消息來源：" + source + "。");
                    JSONObject obj = new JSONObject();
                    obj.put("id", category + "-" + seq);
                    obj.put("category", category);
                    obj.put("tag", tag);
                    obj.put("title", title);
                    obj.put("summary", title + (source.isEmpty() ? "" : "（" + source + "）"));
                    obj.put("script", script);
                    obj.put("source", source.isEmpty() ? "Google 新聞" : source);
                    obj.put("url", link);
                    obj.put("published_at", new SimpleDateFormat("MM-dd", Locale.TAIWAN).format(new Date()));
                    out.put(obj);
                    seq++;
                }
            } finally {
                conn.disconnect();
            }
        }

        private String getText(Element parent, String tag) {
            NodeList nl = parent.getElementsByTagName(tag);
            if (nl.getLength() == 0 || nl.item(0).getTextContent() == null) return "";
            return nl.item(0).getTextContent().replaceAll("<[^>]+>", " ").replaceAll("\\s+", " ").trim();
        }
    }
}
