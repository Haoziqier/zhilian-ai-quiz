package io.github.haoziqier.zhilian;

import android.app.*;
import android.content.*;
import android.database.Cursor;
import android.graphics.Color;
import android.net.Uri;
import android.os.*;
import android.provider.DocumentsContract;
import android.provider.OpenableColumns;
import android.system.Os;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.zip.*;
import org.json.*;
import static java.nio.charset.StandardCharsets.UTF_8;

/** One local WebView. Only packaged resources and completed responses are served. */
public final class Main extends Activity {
    private static final String ROOT = "https://appassets.androidplatform.net/";
    private static final int PICK = 71, TREE = 72, EXPORT = 73, IMPORT = 74;
    private static final int MAX = 32 * 1024 * 1024;
    private static final ExecutorService worker = Executors.newSingleThreadExecutor(
        task -> new Thread(null, task, "quiz", 8 * 1024 * 1024));
    private static boolean ready;
    private static native boolean boot();
    private static native byte[] call(byte[] input);
    private final Map<Integer,byte[]> answers = new ConcurrentHashMap<>();
    private WebView web;
    private File picked;
    private int pending;
    private String backup;
    private int remaining, scanned;
    private JSONArray names;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        picked = new File(getCacheDir(), "picked");
        picked.mkdirs();
        TextView splash = new TextView(this);
        splash.setGravity(Gravity.CENTER);
        splash.setTextSize(20);
        splash.setTextColor(Color.rgb(8,121,103));
        splash.setText("知练\n\n正在打开本地学习空间…");
        setContentView(splash);
        worker.execute(() -> {
            try {
                if (!ready) initialize();
                runOnUiThread(() -> { if (!isDestroyed()) showUI(); });
            } catch (Throwable error) {
                android.util.Log.e("Zhilian","Startup failed",error);
                runOnUiThread(() -> splash.setText("知练启动失败，请检查剩余空间并重启应用。"));
            }
        });
    }

    private void initialize() throws Exception {
        clearFiles();
        String abi = android.os.Process.is64Bit() && Build.SUPPORTED_64_BIT_ABIS[0].equals("x86_64")
            ? "x86_64" : "arm64-v8a";
        File home = new File(getCodeCacheDir(), "runtime-" + getPackageManager()
            .getPackageInfo(getPackageName(), 0).lastUpdateTime + "-" + abi);
        File done = new File(home, ".ready");
        if (!done.isFile()) {
            for (String name : new String[]{"python", abi}) {
                try (ZipInputStream zip = new ZipInputStream(getAssets().open(name + ".zip"))) {
                    for (ZipEntry entry; (entry=zip.getNextEntry()) != null; ) {
                        File dst = new File(home, entry.getName());
                        if (!dst.getCanonicalPath().startsWith(home.getCanonicalPath()+"/"))
                            throw new IOException();
                        dst.getParentFile().mkdirs();
                        try (OutputStream out = new FileOutputStream(dst)) {
                            byte[] buf = new byte[65536];
                            for (int n; (n=zip.read(buf)) != -1; ) out.write(buf,0,n);
                        }
                    }
                }
            }
            done.createNewFile();
        }
        Os.setenv("PYTHONHOME", home.getPath(), true);
        Os.setenv("PYTHONPATH", home.getPath(), true);
        Os.setenv("PYTHONDONTWRITEBYTECODE", "1", true);
        Os.setenv("PYTHONNOUSERSITE", "1", true);
        Os.setenv("SSL_CERT_FILE", home.getPath()+"/cacert.pem", true);
        Os.setenv("ZHILIAN_PRIVATE", getFilesDir().getPath(), true);
        Os.setenv("ZHILIAN_PICKED", picked.getPath(), true);
        Os.setenv("TMPDIR", getCacheDir().getPath(), true);
        System.loadLibrary("crypto_python");
        System.loadLibrary("ssl_python");
        System.loadLibrary("python3.14");
        System.loadLibrary("zhilian");
        ready = boot();
        if (!ready) throw new IOException("Cannot start quiz engine");
    }

    @SuppressWarnings("deprecation")
    private void showUI() {
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onJsConfirm(WebView view, String url, String message, JsResult result) {
                new AlertDialog.Builder(Main.this).setTitle("知练").setMessage(message)
                    .setPositiveButton("继续", (d, n) -> result.confirm())
                    .setNegativeButton("取消", (d, n) -> result.cancel())
                    .setOnCancelListener(d -> result.cancel()).show();
                return true;
            }
        });
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                return true;
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                String u = r.getUrl().toString();
                if (u.startsWith(ROOT) && "GET".equals(r.getMethod())) {
                    String path = u.substring(ROOT.length());
                    if (path.isEmpty()) path="index.html";
                    try {
                        if (path.matches("reply/[0-9]{1,9}")) {
                            byte[] b=answers.remove(Integer.valueOf(path.substring(6)));
                            if (b!=null) return response("application/json",new ByteArrayInputStream(b));
                        }
                        if (Arrays.asList("index.html","styles.css","app.js","book.svg","mark.svg").contains(path)) {
                            String mime=path.endsWith("js") ? "text/javascript" :
                                path.endsWith("css") ? "text/css" :
                                path.endsWith("svg") ? "image/svg+xml" : "text/html";
                            return response(mime, getAssets().open("ui/"+path));
                        }
                    } catch (Exception ignored) {}
                }
                return new WebResourceResponse("text/plain","UTF-8",404,"Missing",
                    Collections.emptyMap(),new ByteArrayInputStream(new byte[0]));
            }
        });
        web.addJavascriptInterface(new Device(), "Zhilian");
        FrameLayout frame = new FrameLayout(this);
        frame.addView(web);
        if (Build.VERSION.SDK_INT >= 35) {
            getWindow().getInsetsController().setSystemBarsAppearance(
                WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS,
                WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS);
        }
        frame.setOnApplyWindowInsetsListener((v,insets) -> {
            if (Build.VERSION.SDK_INT >= 35) {
                android.graphics.Insets bar=insets.getInsets(WindowInsets.Type.systemBars()
                    | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                v.setPadding(bar.left,bar.top,bar.right,bar.bottom);
            }
            return insets;
        });
        setContentView(frame);
        web.loadUrl(ROOT);
    }

    private WebResourceResponse response(String mime, InputStream stream) {
        Map<String,String> headers = new HashMap<>();
        headers.put("Content-Security-Policy","default-src 'self'; object-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'none'");
        headers.put("Cache-Control","no-store");
        return new WebResourceResponse(mime,"UTF-8",200,"OK",headers,stream);
    }
    private void finishJob(int id, byte[] data) {
        answers.put(id, data!=null ? data : "{\"error\":\"操作失败，请重试。\"}".getBytes(UTF_8));
        runOnUiThread(() -> {
            if (!isDestroyed() && web!=null) web.evaluateJavascript("window.receive("+id+")",null);
        });
    }

    final class Device {
        @JavascriptInterface public void send(int id,String action,String input) {
            if (action.matches("files|folder|logs|export")) {
                runOnUiThread(() -> choose(id,action,input));
            } else if (action.matches("status|sample|library|generate|configure|save")) {
                worker.execute(() -> finishJob(id,call(("["+JSONObject.quote(action)+","+input+"]").getBytes(UTF_8))));
            } else finishJob(id,null);
        }
    }

    private void choose(int id,String action,String input) {
        if (pending!=0) { finishJob(id,null); return; }
        pending = id;
        int code = action.equals("export") ? EXPORT : action.equals("logs") ? IMPORT :
            action.equals("folder") ? TREE : PICK;
        Intent intent = new Intent(code==EXPORT ? Intent.ACTION_CREATE_DOCUMENT :
            code==TREE ? Intent.ACTION_OPEN_DOCUMENT_TREE : Intent.ACTION_OPEN_DOCUMENT);
        if (code!=TREE) {
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType(code==EXPORT ? "application/json" : "*/*");
            if (code==PICK) intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE,true);
            if (code==EXPORT) {
                backup=input;
                intent.putExtra(Intent.EXTRA_TITLE,"知练错题-"+System.currentTimeMillis()+".json");
            }
        }
        try { startActivityForResult(intent,code); }
        catch (ActivityNotFoundException error) { backup=null; pending=0; finishJob(id,null); }
    }

    @Override protected void onActivityResult(int code,int status,Intent result) {
        super.onActivityResult(code,status,result);
        int id=pending;
        pending=0;
        String saved=backup;
        backup=null;
        if (id==0) return;
        if (status!=RESULT_OK || result==null) {
            finishJob(id,"{\"cancelled\":true}".getBytes(UTF_8));
            return;
        }
        worker.execute(() -> {
            try {
                Uri uri=result.getData();
                remaining=MAX;
                scanned=0;
                names=new JSONArray();
                if (code==EXPORT) {
                    try (OutputStream out=getContentResolver().openOutputStream(uri,"wt")) {
                        out.write(saved.getBytes(UTF_8));
                    }
                    finishJob(id,"{}".getBytes(UTF_8));
                } else if (code==IMPORT) {
                    ByteArrayOutputStream out=new ByteArrayOutputStream();
                    copy(uri,out);
                    finishJob(id,out.toByteArray());
                } else {
                    if (code==TREE) {
                        walk(uri,DocumentsContract.getTreeDocumentId(uri),"",0);
                    } else {
                        ClipData clips=result.getClipData();
                        if (clips==null) add(uri,null);
                        else for(int i=0;i<clips.getItemCount();i++) add(clips.getItemAt(i).getUri(),null);
                    }
                    if (names.length()==0) {
                        finishJob(id,"{\"error\":\"请选择有文字的 PDF、PPTX 或 ZIP，旧版 PPT 请先转为 PPTX。\"}".getBytes(UTF_8));
                        return;
                    }
                    finishJob(id,call(("[\"picked\",{\"names\":"+names+"}]").getBytes(UTF_8)));
                }
            } catch (Exception error) {
                finishJob(id,"{\"error\":\"文件读写失败。请检查权限、文件类型、存储空间和 32 MB 限制。\"}".getBytes(UTF_8));
            } finally { clearFiles(); }
        });
    }

    private void copy(Uri uri,OutputStream out) throws IOException {
        if (!ContentResolver.SCHEME_CONTENT.equals(uri.getScheme())) throw new IOException();
        try(InputStream in=getContentResolver().openInputStream(uri)) {
            byte[] buf=new byte[65536];
            for(int n;(n=in.read(buf))!=-1;) {
                remaining-=n;
                if (remaining<0) throw new IOException();
                out.write(buf,0,n);
            }
        }
    }

    private void walk(Uri tree,String document,String prefix,int depth) throws IOException {
        if (depth>16) throw new IOException();
        Uri children=DocumentsContract.buildChildDocumentsUriUsingTree(tree,document);
        try(Cursor c=getContentResolver().query(children,new String[]{"document_id","_display_name","mime_type"},null,null,null)){
            while(c!=null && c.moveToNext()) {
                if (++scanned>4000) throw new IOException();
                String name=prefix+c.getString(1);
                if (DocumentsContract.Document.MIME_TYPE_DIR.equals(c.getString(2)))
                    walk(tree,c.getString(0),name+"/",depth+1);
                else add(DocumentsContract.buildDocumentUriUsingTree(tree,c.getString(0)),name);
            }
        }
    }
    private void add(Uri uri,String name) throws IOException {
        if (name==null) {
            try(Cursor c=getContentResolver().query(uri,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)){
                if (c!=null && c.moveToFirst()) name=c.getString(0);
            }
        }
        if (name==null || !name.matches("(?i).+\\.(pdf|pptx|zip)") || name.startsWith("~$")) return;
        if (names.length()>=80) throw new IOException();
        try(OutputStream out=new FileOutputStream(new File(picked,""+names.length()))) { copy(uri,out); }
        names.put(name);
    }
    private void clearFiles() {
        File[] files=picked.listFiles();
        if (files!=null) for(File f:files) f.delete();
    }
    @Override public void onBackPressed() {
        if(web==null) { super.onBackPressed(); return; }
        web.evaluateJavascript("typeof goBack==='function' && goBack()",result -> {
            if (!"true".equals(result)) moveTaskToBack(true);
        });
    }
    @Override public void onDestroy(){
        if(web!=null){ web.removeJavascriptInterface("Zhilian"); web.destroy(); web=null; }
        super.onDestroy();
    }
}
