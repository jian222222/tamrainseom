package com.tamrainseom.app;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.util.Base64;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;

/**
 * 탐라in섬 앱: 배포된 웹사이트(Vercel)를 앱 화면으로 보여 줘요.
 * 서버와 DB(Supabase)는 웹사이트와 똑같은 것을 써요. 앱 안에는 키나 비밀번호가 없어요.
 */
public class MainActivity extends Activity {

    static final String HOME = "https://tamrainseom-docs.vercel.app/";
    static final String HOST = "tamrainseom-docs.vercel.app";
    static final int PICK_FILE = 7;
    static final int MAX_IMAGE_BYTES = 20 * 1024 * 1024;

    private WebView web;
    private ValueCallback<Uri[]> fileCallback;
    private volatile String currentHost = HOST;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        web = new WebView(this);
        web.setBackgroundColor(0xFFFBF7EF);
        setContentView(web);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);          // 로그인 상태와 수첩 저장(localStorage)
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setUserAgentString(s.getUserAgentString() + " TamrainseomApp/1.0");
        CookieManager.getInstance().setAcceptCookie(true);

        web.addJavascriptInterface(new Bridge(), "TamraApp");

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                return openOutsideIfNeeded(req.getUrl());
            }

            @Override
            public void onPageStarted(WebView view, String url, android.graphics.Bitmap icon) {
                Uri u = Uri.parse(url);
                currentHost = u.getHost() == null ? "" : u.getHost();
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (req.isForMainFrame()) showOffline();
            }
        });

        web.setWebChromeClient(new WebChromeClient() {
            // 수첩의 '내 사진 넣기'
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> cb, FileChooserParams params) {
                if (fileCallback != null) fileCallback.onReceiveValue(null);
                fileCallback = cb;
                try {
                    startActivityForResult(params.createIntent(), PICK_FILE);
                } catch (ActivityNotFoundException e) {
                    fileCallback = null;
                    toast("사진을 고를 앱이 없어요.");
                    return false;
                }
                return true;
            }
        });

        // 사이트가 앱 연결(TamraApp)을 못 쓰는 경우를 위한 예비: 내려받기 링크 처리
        web.setDownloadListener((url, userAgent, disposition, mime, length) -> {
            if (url.startsWith("data:")) {
                saveDataUrl(url, "tamrainseom-" + System.currentTimeMillis() + ".png");
            } else if (url.startsWith("blob:")) {
                String js = "(function(){fetch(" + quote(url) + ").then(function(r){return r.blob()})"
                        + ".then(function(b){var f=new FileReader();f.onloadend=function(){TamraApp.saveImage(f.result,'tamrainseom-" + System.currentTimeMillis() + ".png')};f.readAsDataURL(b)})"
                        + ".catch(function(){})})()";
                web.evaluateJavascript(js, null);
            } else {
                openOutside(Uri.parse(url));
            }
        });

        if (savedInstanceState != null) web.restoreState(savedInstanceState);
        else web.loadUrl(HOME);
    }

    /** 우리 사이트는 앱 안에서, 그 밖의 주소(카카오맵, 배편 예매 등)는 휴대폰 브라우저나 해당 앱으로 열어요. */
    private boolean openOutsideIfNeeded(Uri u) {
        String scheme = u.getScheme() == null ? "" : u.getScheme();
        if ("https".equals(scheme) && HOST.equals(u.getHost())) return false;
        if ("about".equals(scheme)) return false;
        openOutside(u);
        return true;
    }

    private void openOutside(Uri u) {
        try {
            Intent i;
            if ("intent".equals(u.getScheme())) {
                i = Intent.parseUri(u.toString(), Intent.URI_INTENT_SCHEME);
                i.addCategory(Intent.CATEGORY_BROWSABLE);
                i.setComponent(null);
                i.setSelector(null);
                try {
                    startActivity(i);
                } catch (ActivityNotFoundException e) {
                    String fallback = i.getStringExtra("browser_fallback_url");
                    if (fallback != null) startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(fallback)));
                }
                return;
            }
            i = new Intent(Intent.ACTION_VIEW, u);
            i.addCategory(Intent.CATEGORY_BROWSABLE);
            startActivity(i);
        } catch (Exception e) {
            toast("이 링크를 열 수 있는 앱이 없어요.");
        }
    }

    private void showOffline() {
        String html = "<!doctype html><html lang='ko'><meta charset='utf-8'>"
                + "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                + "<body style='margin:0;min-height:100vh;display:flex;flex-direction:column;align-items:center;"
                + "justify-content:center;gap:14px;background:#FBF7EF;color:#1F3A4D;font-family:sans-serif;text-align:center;padding:24px'>"
                + "<div style='font-size:20px;font-weight:700'>섬까지 신호가 닿지 않아요</div>"
                + "<div style='font-size:15px;line-height:1.6'>인터넷 연결을 확인하고<br>다시 시도해 주세요.</div>"
                + "<button onclick=\"location.href='" + HOME + "'\" style='margin-top:8px;padding:12px 22px;border:0;"
                + "border-radius:999px;background:#F28C28;color:#fff;font-size:16px;font-weight:700'>다시 시도</button>"
                + "</body></html>";
        web.loadDataWithBaseURL(null, html, "text/html", "utf-8", null);
    }

    /** 사이트에서 부르는 앱 기능. 우리 사이트가 열려 있을 때만 동작해요. */
    private class Bridge {
        @JavascriptInterface
        public void saveImage(String dataUrl, String name) {
            if (!HOST.equals(currentHost)) return;
            runOnUiThread(() -> saveDataUrl(dataUrl, name));
        }

        @JavascriptInterface
        public void share(String title, String text) {
            if (!HOST.equals(currentHost)) return;
            runOnUiThread(() -> {
                Intent send = new Intent(Intent.ACTION_SEND);
                send.setType("text/plain");
                send.putExtra(Intent.EXTRA_SUBJECT, title);
                send.putExtra(Intent.EXTRA_TEXT, text);
                startActivity(Intent.createChooser(send, title));
            });
        }
    }

    /** 수첩 이미지를 휴대폰 사진첩의 '탐라in섬' 앨범에 저장해요. */
    private void saveDataUrl(String dataUrl, String name) {
        try {
            int comma = dataUrl == null ? -1 : dataUrl.indexOf(',');
            if (comma < 0 || !dataUrl.startsWith("data:image/") || !dataUrl.substring(0, comma).contains(";base64")) {
                toast("이미지를 저장하지 못했어요.");
                return;
            }
            String mime = dataUrl.substring(5, dataUrl.indexOf(';'));
            byte[] bytes = Base64.decode(dataUrl.substring(comma + 1), Base64.DEFAULT);
            if (bytes.length == 0 || bytes.length > MAX_IMAGE_BYTES) {
                toast("이미지를 저장하지 못했어요.");
                return;
            }
            String safe = (name == null || name.isEmpty() ? "tamrainseom.png" : name).replaceAll("[\\\\/:*?\"<>|]", "_");

            if (Build.VERSION.SDK_INT >= 29) {
                ContentResolver cr = getContentResolver();
                ContentValues cv = new ContentValues();
                cv.put(MediaStore.MediaColumns.DISPLAY_NAME, safe);
                cv.put(MediaStore.MediaColumns.MIME_TYPE, mime);
                cv.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/탐라in섬");
                cv.put(MediaStore.MediaColumns.IS_PENDING, 1);
                Uri uri = cr.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, cv);
                if (uri == null) throw new IllegalStateException("no uri");
                try (OutputStream os = cr.openOutputStream(uri)) {
                    if (os == null) throw new IllegalStateException("no stream");
                    os.write(bytes);
                }
                cv.clear();
                cv.put(MediaStore.MediaColumns.IS_PENDING, 0);
                cr.update(uri, cv, null, null);
                toast("사진첩의 '탐라in섬' 앨범에 저장했어요.");
            } else {
                File dir = getExternalFilesDir(Environment.DIRECTORY_PICTURES);
                if (dir == null) throw new IllegalStateException("no dir");
                File out = new File(dir, safe);
                try (FileOutputStream os = new FileOutputStream(out)) {
                    os.write(bytes);
                }
                toast("저장했어요: " + out.getAbsolutePath());
            }
        } catch (Exception e) {
            toast("이미지를 저장하지 못했어요.");
        }
    }

    private static String quote(String s) {
        return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'";
    }

    private void toast(String msg) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show();
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode == PICK_FILE && fileCallback != null) {
            fileCallback.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(resultCode, data));
            fileCallback = null;
            return;
        }
        super.onActivityResult(requestCode, resultCode, data);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
    }

    @Override
    protected void onPause() {
        web.onPause();
        CookieManager.getInstance().flush();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }
}
