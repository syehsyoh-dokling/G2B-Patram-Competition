package app.g2b.phone;

import android.app.Activity;
import android.app.DownloadManager;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.print.PrintAttributes;
import android.print.PrintManager;
import android.provider.MediaStore;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

/**
 * The pages of G2B on the phone, as on the computer and with the same login: to approve with everything in sight, and for work with one photo (passbook, papers of a driver, lorry receipt). The pages come from the server, so they are always the newest ones.
 * Only pages of this one server open here; every other link goes to the browser of the phone.
 */
public class DeskActivity extends Activity {
    static final String SERVER = "server", PATH = "path";
    private static final int CHOOSE = 1, GREEN = Color.rgb(20, 82, 58);

    private Uri home;
    private WebView web;
    private LinearLayout trouble;
    private ValueCallback<Uri[]> waiting;
    private Uri photo;
    private boolean failed;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        String server = getIntent().getStringExtra(SERVER);
        if (server == null) {
            finish();
            return;
        }
        home = Uri.parse(server + "/");
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setUseWideViewPort(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setUserAgentString(s.getUserAgentString() + " G2BApp/" + version());
        web.addJavascriptInterface(new Paper(), "G2BPaper");
        web.setWebViewClient(new Pages());
        web.setWebChromeClient(new Files());
        web.setDownloadListener((url, agent, disposition, type, size) -> download(url, disposition, type));
        FrameLayout all = new FrameLayout(this);
        all.addView(web, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        all.addView(trouble = trouble(server), new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(all);
        String path = getIntent().getStringExtra(PATH);
        if (b == null || web.restoreState(b) == null) web.loadUrl(home + (path != null && path.startsWith("#/") ? path : ""));
    }

    private String version() {
        try {
            return getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
        } catch (android.content.pm.PackageManager.NameNotFoundException e) {
            return "";
        }
    }

    private boolean ours(Uri u) {
        return u != null && home.getScheme().equalsIgnoreCase(u.getScheme()) && home.getHost().equalsIgnoreCase(u.getHost()) && home.getPort() == u.getPort();
    }

    // ---------------------------------------------------------------- pages
    private final class Pages extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            Uri u = r.getUrl();
            if (ours(u)) return false;
            String how = u.getScheme() == null ? "" : u.getScheme();
            if (r.isForMainFrame() && (how.equals("https") || how.equals("http") || how.equals("mailto") || how.equals("tel"))) try {
                startActivity(new Intent(Intent.ACTION_VIEW, u));
            } catch (ActivityNotFoundException e) {
                say("No app on this phone opens this link");
            }
            return true;
        }

        @Override
        public void onPageStarted(WebView v, String url, Bitmap icon) {
            failed = false;
        }

        @Override
        public void onPageFinished(WebView v, String url) {
            if (!failed) trouble.setVisibility(View.GONE);
            v.evaluateJavascript("window.print = function () { G2BPaper.print(); }", null);
        }

        @Override
        public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
            if (!r.isForMainFrame()) return;
            failed = true;
            trouble.setVisibility(View.VISIBLE);
        }

        @Override
        public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
            finish(); // the first page of the app is still there
            return true;
        }
    }

    /** window.print() of the pages: the print window of Android, which also saves a PDF. */
    private final class Paper {
        @JavascriptInterface
        public void print() {
            runOnUiThread(() -> {
                PrintManager m = (PrintManager) getSystemService(Context.PRINT_SERVICE);
                if (m == null) say("This phone cannot print");
                else m.print("G2B", web.createPrintDocumentAdapter("G2B"), new PrintAttributes.Builder().build());
            });
        }
    }

    // ---------------------------------------------------------------- files, in and out
    private final class Files extends WebChromeClient {
        @Override
        public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> give, FileChooserParams p) {
            if (waiting != null) waiting.onReceiveValue(null);
            waiting = give;
            Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
            i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, p.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
            Intent camera = pictures(p.getAcceptTypes()) ? camera() : null; // a passbook, a bill or the papers of a driver are photographed at once
            if (camera != null) i = Intent.createChooser(i, "Photograph or choose").putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[] {camera});
            try {
                startActivityForResult(i, CHOOSE);
            } catch (ActivityNotFoundException e) {
                waiting = null;
                say("Files cannot be chosen on this phone");
                return false;
            }
            return true;
        }
    }

    private static boolean pictures(String[] types) {
        String all = String.join(",", types == null ? new String[0] : types).toLowerCase(java.util.Locale.US);
        return all.isEmpty() || all.contains("image") || all.contains(".jp") || all.contains(".png");
    }

    private Intent camera() {
        ContentValues v = new ContentValues();
        v.put(MediaStore.Images.Media.DISPLAY_NAME, "G2B_" + System.currentTimeMillis() + ".jpg");
        v.put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg");
        v.put(MediaStore.Images.Media.RELATIVE_PATH, "Pictures/G2B");
        forget();
        photo = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, v);
        if (photo == null) return null;
        Intent i = new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, photo);
        i.setClipData(ClipData.newRawUri("", photo));
        return i.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
    }

    /** The empty picture that was prepared for the camera is removed again. */
    private void forget() {
        if (photo != null) getContentResolver().delete(photo, null, null);
        photo = null;
    }

    @Override
    protected void onActivityResult(int what, int result, Intent data) {
        super.onActivityResult(what, result, data);
        if (what != CHOOSE || waiting == null) return;
        Uri[] chosen = null;
        if (result == RESULT_OK && data != null) {
            if (data.getClipData() != null) {
                chosen = new Uri[data.getClipData().getItemCount()];
                for (int k = 0; k < chosen.length; k++) chosen[k] = data.getClipData().getItemAt(k).getUri();
            } else if (data.getData() != null) chosen = new Uri[] {data.getData()};
        }
        if (chosen == null && result == RESULT_OK && photo != null) { // the camera gives no address back, it filled the prepared one
            chosen = new Uri[] {photo};
            photo = null;
        }
        forget();
        waiting.onReceiveValue(chosen);
        waiting = null;
    }

    private void download(String url, String disposition, String type) {
        Uri u = Uri.parse(url);
        if (!ours(u)) return; // the login goes to this server only
        try {
            String name = URLUtil.guessFileName(url, disposition, type), cookie = CookieManager.getInstance().getCookie(url);
            DownloadManager.Request r = new DownloadManager.Request(u).setTitle(name).setMimeType(type)
                    .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                    .setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name);
            if (cookie != null) r.addRequestHeader("Cookie", cookie);
            ((DownloadManager) getSystemService(Context.DOWNLOAD_SERVICE)).enqueue(r);
            say(name + " goes to Downloads");
        } catch (RuntimeException e) {
            say("This file cannot be saved on this phone");
        }
    }

    // ---------------------------------------------------------------- the life of the page
    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack() && trouble.getVisibility() != View.VISIBLE) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onSaveInstanceState(Bundle b) {
        super.onSaveInstanceState(b);
        if (web != null) web.saveState(b);
    }

    @Override
    protected void onPause() {
        super.onPause();
        CookieManager.getInstance().flush(); // the login is still there after the app was closed
    }

    @Override
    protected void onDestroy() {
        if (waiting != null) waiting.onReceiveValue(null);
        waiting = null;
        if (web != null) {
            ((ViewGroup) web.getParent()).removeView(web);
            web.destroy();
        }
        super.onDestroy();
    }

    // ---------------------------------------------------------------- when the server does not answer
    private LinearLayout trouble(String server) {
        int d = Math.round(getResources().getDisplayMetrics().density);
        LinearLayout p = new LinearLayout(this);
        p.setOrientation(LinearLayout.VERTICAL);
        p.setGravity(Gravity.CENTER_VERTICAL);
        p.setPadding(28 * d, 28 * d, 28 * d, 28 * d);
        p.setBackgroundColor(Color.rgb(246, 247, 244));
        p.setClickable(true);
        TextView head = new TextView(this), body = new TextView(this);
        head.setText("G2B cannot be reached");
        head.setTextSize(24);
        head.setTextColor(GREEN);
        body.setText("No answer from " + server + ". Is G2B running on the computer, and is this phone in the same Wi-Fi?");
        body.setTextSize(17);
        body.setTextColor(Color.rgb(27, 36, 31));
        body.setPadding(0, 10 * d, 0, 20 * d);
        Button again = new Button(this), back = new Button(this);
        again.setText("Try again");
        again.setAllCaps(false);
        again.setOnClickListener(v -> web.loadUrl(home.toString()));
        back.setText("Back to the start");
        back.setAllCaps(false);
        back.setOnClickListener(v -> finish());
        p.addView(head);
        p.addView(body);
        p.addView(again);
        p.addView(back);
        p.setVisibility(View.GONE);
        return p;
    }

    private void say(String text) {
        Toast.makeText(this, text, Toast.LENGTH_LONG).show();
    }
}
