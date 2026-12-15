package hu.martel67.palyazatfigyelo;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.TextView;

import androidx.swiperefreshlayout.widget.SwipeRefreshLayout;

public class MainActivity extends Activity {
    private static final String HOME = "https://martel67.github.io/palyazatfigyelo/";
    private static final String HOST = "martel67.github.io";

    private WebView web;
    private SwipeRefreshLayout swipe;
    private TextView offline;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        setContentView(R.layout.main);
        web = findViewById(R.id.web);
        swipe = findViewById(R.id.swipe);
        offline = findViewById(R.id.offline);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        web.setBackgroundColor(0xFF141618);
        web.addJavascriptInterface(new ShareBridge(), "AndroidShare");

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                Uri u = req.getUrl();
                if (HOST.equals(u.getHost())) return false;
                openOutside(u);
                return true;
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                swipe.setRefreshing(false);
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (req.isForMainFrame()) {
                    swipe.setRefreshing(false);
                    offline.setVisibility(View.VISIBLE);
                }
            }
        });

        swipe.setColorSchemeColors(0xFFE5482B);
        swipe.setProgressBackgroundColorSchemeColor(0xFF1E2124);
        swipe.setOnRefreshListener(this::reload);
        swipe.setOnChildScrollUpCallback((parent, child) -> web.getScrollY() > 0);
        offline.setOnClickListener(v -> reload());

        if (saved != null) web.restoreState(saved);
        else web.loadUrl(HOME);
    }

    private class ShareBridge {
        @JavascriptInterface
        public void share(String title, String text) {
            runOnUiThread(() -> {
                Intent send = new Intent(Intent.ACTION_SEND);
                send.setType("text/plain");
                send.putExtra(Intent.EXTRA_SUBJECT, title);
                send.putExtra(Intent.EXTRA_TEXT, text);
                try {
                    startActivity(Intent.createChooser(send, "Megosztás"));
                } catch (ActivityNotFoundException ignored) {
                }
            });
        }
    }

    private void reload() {
        offline.setVisibility(View.GONE);
        swipe.setRefreshing(true);
        String cur = web.getUrl();
        web.loadUrl(cur == null || cur.isEmpty() ? HOME : cur);
    }

    private void openOutside(Uri u) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, u));
        } catch (ActivityNotFoundException ignored) {
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }
}
