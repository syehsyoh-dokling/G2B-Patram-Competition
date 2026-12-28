package app.g2b.phone;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ContentValues;
import android.content.Intent;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.text.InputType;
import android.util.Size;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ArrayAdapter;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/**
 * The work that is done standing up: photograph and send papers instead of an email, and hear at once what was decided.
 * Transport (driver, truck owner, manager): the three papers of a truck, the truck at the gate, and a ring when the truck may drive or not.
 * Staff (gate guard, purchase desk): the same, and the newest trucks.
 * Shop (business owner): photograph bills for the purchase books, enter sales and expenses, see a short summary. The code from the computer decides which.
 * Everybody with an account: what waits for an approval, with a ring, and the pages of G2B with their own login (DeskActivity).
 */
public class MainActivity extends Activity {
    private static final String[] PAPERS = {"Tax invoice", "E-way bill", "Lorry receipt"};
    private static final int PHOTO = 1, FILES = 2, GATE = 3, BILL = 4, MOST = 20_000_000;
    private static final int GREEN = Color.rgb(20, 82, 58), INK = Color.rgb(27, 36, 31), MUTED = Color.rgb(90, 102, 95), RED = Color.rgb(160, 38, 30);

    static final String TAB = "tab";
    static final int SEND = 0, TRUCKS = 1, OFFICE = 2;
    private static final int AMBER = Color.rgb(138, 90, 0);

    private SharedPreferences kept;
    private int tab;
    private boolean quiet, shown;
    private final android.os.Handler clock = new android.os.Handler(android.os.Looper.getMainLooper());
    private final Uri[] papers = new Uri[3];
    private ArrayList<Uri> files = new ArrayList<>();
    private Uri gate, pending;
    private ArrayList<Uri> bills = new ArrayList<>();
    private String onceBills = "", onceEntry = "", summary = "", asked = "";
    private final String[] typed = {"", "", "", ""}; // sales: cash, bank, credit; expense: amount. Kept until they have arrived
    private int rateAt = 2, whatAt, wayAt;
    private static final String[] RATES = {"0", "3", "5", "18", "40"}, COSTS = {"Rent", "Salaries and wages", "Electricity", "Transport", "Telephone and internet", "Repairs", "Insurance", "Rates and taxes", "Bank charges and interest", "Other expenses"};
    private int slot;
    private String note = "", oncePapers = "", onceGate = "", said = "";
    private boolean busy, bad;
    private TextView status;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        kept = getSharedPreferences("g2b", MODE_PRIVATE);
        if (b != null) { // the camera may push this app out of the memory
            for (int k = 0; k < 3; k++) papers[k] = b.getParcelable("paper" + k);
            files = b.getParcelableArrayList("files");
            gate = b.getParcelable("gate");
            pending = b.getParcelable("pending");
            bills = b.getParcelableArrayList("bills");
            onceBills = b.getString("onceBills", "");
            slot = b.getInt("slot");
            note = b.getString("note", "");
            oncePapers = b.getString("oncePapers", "");
            onceGate = b.getString("onceGate", "");
            tab = b.getInt(TAB);
        } else take(getIntent());
        Watch.channels(this);
        Watch.plan(this);
        show();
        if (shop()) look();
        else if (b == null && kept.getString("key", "").isEmpty() && !test().isEmpty()) open("staff");
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        take(i);
        show();
    }

    /** From a notification, or pictures that another app shares (WhatsApp, the gallery): they become the papers of a truck, or bills of the shop. */
    @SuppressWarnings("deprecation")
    private void take(Intent i) {
        if (i == null) return;
        if (i.hasExtra(TAB)) tab = i.getIntExtra(TAB, SEND);
        ArrayList<Uri> got = new ArrayList<>();
        if (Intent.ACTION_SEND.equals(i.getAction())) {
            Uri one = i.getParcelableExtra(Intent.EXTRA_STREAM);
            if (one != null) got.add(one);
        } else if (Intent.ACTION_SEND_MULTIPLE.equals(i.getAction())) {
            ArrayList<Uri> all = i.getParcelableArrayListExtra(Intent.EXTRA_STREAM);
            if (all != null) got.addAll(all);
        }
        got.removeIf(u -> u == null || !"content".equals(u.getScheme()));
        if (got.isEmpty()) return;
        tab = SEND;
        bad = false;
        if (kept.getString("key", "").isEmpty()) {
            bad = true;
            said = "Join this phone first. Then share the pictures again.";
        } else if (shop()) {
            bills.addAll(got);
            onceBills = "";
            said = "The shared bills are below. Send them when you are ready.";
        } else {
            files = got;
            java.util.Arrays.fill(papers, null);
            oncePapers = "";
            said = "The shared papers are below. Write the truck number and send them.";
        }
    }

    // ---------------------------------------------------------------- what was decided, while the app is open
    private final Runnable tick = () -> {
        if (shown && !(getCurrentFocus() instanceof EditText)) fresh();
        next();
    };

    private void next() {
        clock.removeCallbacks(tick);
        if (shown) clock.postDelayed(tick, 20_000);
    }

    @Override
    protected void onResume() {
        super.onResume();
        shown = true;
        fresh();
        next();
    }

    @Override
    protected void onPause() {
        shown = false;
        clock.removeCallbacks(tick);
        super.onPause();
    }

    /** One look at the server that nobody has to wait for. */
    private void fresh() {
        if (quiet || kept.getString("server", "").isEmpty()) return;
        quiet = true;
        new Thread(() -> {
            try {
                Watch.check(getApplicationContext(), true);
            } catch (IOException e) {
                // the page keeps what it knows
            }
            runOnUiThread(() -> {
                quiet = false;
                Watch.plan(this);
                if (shown && !busy && (tab != SEND || kept.getBoolean("alone", false)) && !(getCurrentFocus() instanceof EditText)) show();
            });
        }).start();
    }

    private void askToRing() {
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(RING) != android.content.pm.PackageManager.PERMISSION_GRANTED) requestPermissions(new String[] {RING}, 9);
    }

    private boolean mayRing() {
        return getSystemService(android.app.NotificationManager.class).areNotificationsEnabled();
    }

    private static final String RING = "android.permission.POST_NOTIFICATIONS";

    @Override
    public void onRequestPermissionsResult(int what, String[] names, int[] answers) {
        super.onRequestPermissionsResult(what, names, answers);
        show();
    }

    /** The address in an app that was built for a test (build_apk.py --test ADDRESS); empty in the usual one. */
    private String test() {
        int id = getResources().getIdentifier("test_server", "string", getPackageName());
        return id == 0 ? "" : getString(id);
    }

    /** Without a code and without typing; the server must allow it. */
    private void open(String role) {
        run("Opening", () -> {
            joined(Sender.address(test()), Sender.join(test(), "", Build.MODEL, role), Build.MODEL);
            return "";
        });
    }

    private void joined(String at, String[] got, String called) {
        if (!at.equals(kept.getString("server", ""))) Watch.forget(this);
        kept.edit().putString("server", at).putString("key", got[0]).putString("company", got[1]).putString("role", got[2]).putString("name", called).commit();
    }

    private boolean shop() {
        return "shop".equals(kept.getString("role", "")) && !kept.getString("key", "").isEmpty();
    }

    @Override
    protected void onSaveInstanceState(Bundle b) {
        super.onSaveInstanceState(b);
        for (int k = 0; k < 3; k++) b.putParcelable("paper" + k, papers[k]);
        b.putParcelableArrayList("files", files);
        b.putParcelable("gate", gate);
        b.putParcelable("pending", pending);
        b.putParcelableArrayList("bills", bills);
        b.putString("onceBills", onceBills);
        b.putInt("slot", slot);
        b.putString("note", note);
        b.putString("oncePapers", oncePapers);
        b.putString("onceGate", onceGate);
        b.putInt(TAB, tab);
    }

    // ---------------------------------------------------------------- the pages
    private void show() {
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(20), dp(20), dp(20), dp(40));
        page.setBackgroundColor(Color.rgb(246, 247, 244));
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.addView(page);
        page.addView(text("G2B", 30, GREEN, true));
        boolean joined = !kept.getString("key", "").isEmpty(), alone = !joined && kept.getBoolean("alone", false);
        if (!joined && !alone) {
            join(page);
            setContentView(scroll);
            return;
        }
        page.addView(text(kept.getString("company", "") + (shop() ? ", business owner" : ""), 16, MUTED, false));
        page.addView(status = text(said, 17, bad ? RED : GREEN, true));
        if (alone || tab == OFFICE) office(page, alone);
        else if (shop()) desk(page);
        else if (tab == TRUCKS) decided(page);
        else work(page);
        LinearLayout all = new LinearLayout(this);
        all.setOrientation(LinearLayout.VERTICAL);
        all.addView(scroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        if (!alone) all.addView(tabs());
        setContentView(all);
    }

    private View tabs() {
        LinearLayout row = new LinearLayout(this);
        row.setBackgroundColor(Color.WHITE);
        row.setElevation(dp(8));
        int waits = Watch.waiting(this).size();
        String[] names = shop() ? new String[] {"Bills", "Sales", "Approvals"} : new String[] {"Send", "Trucks", "Approvals"};
        for (int k = 0; k < names.length; k++) {
            final int n = k;
            boolean on = tab == k;
            TextView t = text(names[k] + (k == OFFICE && waits > 0 ? " (" + waits + ")" : ""), 16, on ? Color.WHITE : GREEN, true);
            t.setGravity(Gravity.CENTER);
            t.setMinHeight(dp(56));
            t.setBackgroundColor(on ? GREEN : Color.WHITE);
            t.setClickable(true);
            t.setFocusable(true);
            t.setSelected(on);
            t.setContentDescription(names[k] + (on ? ", selected" : "") + (k == OFFICE && waits > 0 ? ", " + waits + " waiting" : ""));
            t.setOnClickListener(v -> { tab = n; said = busy ? said : ""; show(); fresh(); });
            row.addView(t, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        }
        return row;
    }

    private void join(LinearLayout page) {
        page.addView(text("Verify Prior to Pay", 16, MUTED, false));
        if (!test().isEmpty()) {
            page.addView(text("Test version, no code needed", 22, INK, true));
            page.addView(text(test(), 15, MUTED, false));
            page.addView(button(busy ? "Please wait" : "Papers and trucks", true, () -> open("staff")));
            page.addView(button(busy ? "Please wait" : "My shop", false, () -> open("shop")));
            page.addView(status = text(said, 16, bad ? RED : GREEN, true));
            return;
        }
        page.addView(text("Join this phone", 22, INK, true));
        page.addView(text("In G2B on the computer, open User Management, Mobile Devices. Choose who will use this phone, and write the address and the code from there.", 16, INK, false));
        EditText server = field("Address of G2B", "http://192.168.1.5:8100", kept.getString("server", ""), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI, page);
        EditText code = field("Code", "1234 5678", "", InputType.TYPE_CLASS_PHONE, page);
        EditText name = field("Name of this phone", "Gate 1", kept.getString("name", ""), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_WORDS, page);
        page.addView(status = text(said, 16, bad ? RED : GREEN, true));
        page.addView(button(busy ? "Please wait" : "Join", true, () -> {
            String s = server.getText().toString(), c = code.getText().toString(), n = name.getText().toString().trim();
            if (n.isEmpty()) n = Build.MODEL;
            final String called = n;
            run("Joining", () -> {
                String at = Sender.address(s);
                joined(at, Sender.join(at, c, called), called);
                return "This phone is joined.";
            });
        }));

        LinearLayout all = card(page);
        all.addView(text("You have an account", 21, INK, true));
        all.addView(text("To approve payments and to hear when something waits for you. Write the address above, then log in with your email and password. No code is needed.", 15, MUTED, false));
        all.addView(button(busy ? "Please wait" : "Log in to G2B", false, () -> whole(server.getText().toString())));
    }

    /** All pages of G2B, as on the computer. The address is checked first: without encryption only in the own network. */
    private void whole(String typed) {
        if (typed.trim().isEmpty()) {
            tell("Write the address of G2B first", true);
            return;
        }
        run("Opening", () -> {
            String at = Sender.address(typed);
            if (!at.equals(kept.getString("server", ""))) Watch.forget(this);
            kept.edit().putString("server", at).putBoolean("alone", kept.getString("key", "").isEmpty()).commit();
            runOnUiThread(() -> page(""));
            return "";
        });
    }

    private void page(String path) {
        startActivity(new Intent(this, DeskActivity.class).putExtra(DeskActivity.SERVER, kept.getString("server", "")).putExtra(DeskActivity.PATH, path));
    }

    /** What waits for the person who is logged in, and the pages that are useful on the way. */
    private void office(LinearLayout page, boolean alone) {
        boolean in = Watch.loggedIn(this);
        if (!in) {
            LinearLayout c = card(page);
            c.addView(text("Approvals", 21, INK, true));
            c.addView(text("Log in with your email and password. This phone then rings when a payment waits for your approval, a truck is on hold, or papers need a person.", 15, MUTED, false));
            c.addView(button("Log in to G2B", true, () -> page("")));
        } else {
            ring(page);
            List<String[]> waits = Watch.waiting(this);
            LinearLayout c = card(page);
            c.addView(text(waits.isEmpty() ? "Nothing waits for you" : waits.size() == 1 ? "1 thing waits for you" : waits.size() + " things wait for you", 21, INK, true));
            for (int k = 0; k < Math.min(waits.size(), 12); k++) {
                final String[] w = waits.get(k);
                c.addView(line());
                c.addView(text(w[1], 17, w[0].equals(News.STOP) ? RED : AMBER, true));
                c.addView(text(w[2], 15, INK, false));
                c.addView(button("Open", false, () -> page(w[3])));
            }
            if (waits.size() > 12) c.addView(button("Show all", false, () -> page("#/")));
            LinearLayout g = card(page);
            g.addView(text("Open in G2B", 21, INK, true));
            String[][] ways = {{"Dashboard", "#/"}, {"Dispatch Approval", "#/passes"}, {"Supplier Payments", "#/payments"}, {"New purchase", "#/new"}, {"Vendor Directory", "#/vendors"}, {"Ask Patram", "#/library"}};
            for (String[] w : ways) g.addView(button(w[0], false, () -> page(w[1])));
        }
        if (alone) page.addView(button("Join this phone with a code", false, () -> { kept.edit().remove("alone").commit(); tell("", false); }));
        else leave(page);
    }

    /** Whether this phone rings, and the switch for a whole shift. */
    private void ring(LinearLayout page) {
        LinearLayout c = card(page);
        boolean on = WatchService.shift;
        c.addView(text("Notifications", 21, INK, true));
        if (!mayRing()) {
            c.addView(text("They are switched off for G2B, so this phone stays silent.", 15, RED, false));
            c.addView(button("Allow notifications", true, () -> {
                if (Build.VERSION.SDK_INT >= 33 && !kept.getBoolean("asked", false)) {
                    kept.edit().putBoolean("asked", true).commit();
                    askToRing();
                } else startActivity(new Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(android.provider.Settings.EXTRA_APP_PACKAGE, getPackageName()));
            }));
            return;
        }
        c.addView(text(on ? "At once, until you switch it off or for 12 hours." : "This phone looks about every 15 minutes, later while it sleeps. Switch this on for a shift to hear it at once.", 15, MUTED, false));
        c.addView(button(on ? "Stop ringing at once" : "Ring at once during my shift", !on, () -> {
            if (on) stopService(new Intent(this, WatchService.class));
            else startForegroundService(new Intent(this, WatchService.class).putExtra(WatchService.SHIFT, true));
            clock.postDelayed(this::show, 400);
        }));
    }

    /** The trucks this phone follows, and for the staff the newest ones. */
    private void decided(LinearLayout page) {
        final boolean staff = "staff".equals(kept.getString("role", ""));
        ring(page);
        LinearLayout r = card(page);
        r.addView(text("My trucks", 21, INK, true));
        List<String> mine = Watch.followed(this);
        if (mine.isEmpty()) r.addView(text("A truck is followed when you send its papers with the number, or when you add it here.", 15, MUTED, false));
        for (String v : mine) {
            r.addView(line());
            String now = Watch.said(this, v);
            if (now.isEmpty() || News.trucks(now).isEmpty()) {
                r.addView(text(v, 19, INK, true));
                r.addView(text("No decision yet", 16, MUTED, false));
            } else decision(r, News.trucks(now).get(0));
            r.addView(button("Stop following " + v, false, () -> { Watch.follow(this, v, false); show(); }));
        }
        r.addView(line());
        EditText which = field("Number of the truck", "MH 19 DA 2278", asked, InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS, r);
        r.addView(button(busy ? "Please wait" : "Follow this truck", true, () -> {
            asked = which.getText().toString().trim();
            final String v = asked;
            if (!Watch.number(v)) {
                tell("Type the whole number of the truck", true);
                return;
            }
            askToRing();
            run("Asking", () -> {
                Sender.trucks(kept.getString("server", ""), kept.getString("key", ""), v); // says at once if it cannot be asked
                Watch.follow(this, v, true);
                Watch.check(this, false);
                asked = "";
                return "";
            });
        }));
        if (!staff) return;
        LinearLayout n = card(page);
        n.addView(text("The newest trucks", 21, INK, true));
        List<News.Item> all = News.trucks(kept.getString("newest", ""));
        if (all.isEmpty()) n.addView(text("No truck yet", 16, MUTED, false));
        for (News.Item i : all) {
            n.addView(line());
            decision(n, i);
        }
    }

    private void decision(LinearLayout into, News.Item i) {
        into.addView(text(i.title, 19, i.sign.equals(News.STOP) ? RED : i.sign.equals(News.LOOK) ? AMBER : GREEN, true));
        into.addView(text(i.text, 16, INK, false));
    }

    private View line() {
        View v = new View(this);
        v.setBackgroundColor(Color.rgb(214, 220, 213));
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1));
        p.topMargin = p.bottomMargin = dp(12);
        v.setLayoutParams(p);
        return v;
    }

    /** Papers and pictures of trucks. A photo sent here takes the place of an email with the papers. */
    private void work(LinearLayout page) {
        LinearLayout a = card(page);
        a.addView(text("Papers of a truck", 21, INK, true));
        a.addView(text("No email needed: one picture for each paper, flat and without shadow.", 15, MUTED, false));
        EditText about = field("Number of the truck", "MH 19 DA 2278", note, InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS, a);
        about.addTextChangedListener(new android.text.TextWatcher() { // kept while the camera is open
            @Override public void beforeTextChanged(CharSequence s, int from, int count, int after) { }
            @Override public void onTextChanged(CharSequence s, int from, int before, int count) { note = s.toString(); }
            @Override public void afterTextChanged(android.text.Editable e) { }
        });
        a.addView(text("With the number this phone rings when the truck may drive, or not.", 15, MUTED, false));
        for (int k = 0; k < 3; k++) {
            final int n = k;
            LinearLayout row = new LinearLayout(this);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setPadding(0, dp(8), 0, 0);
            row.addView(picture(papers[k]));
            TextView t = text(PAPERS[k], 17, INK, false);
            row.addView(t, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
            row.addView(button(papers[k] == null ? "Photo" : "Again", false, () -> { slot = n; photograph(PHOTO); }), new LinearLayout.LayoutParams(dp(110), dp(50)));
            a.addView(row);
        }
        a.addView(button(files.isEmpty() ? "Or choose pictures or a PDF" : files.size() + (files.size() == 1 ? " file" : " files") + " chosen", false, this::choose));
        a.addView(button(busy ? "Please wait" : "Send the papers", true, this::sendPapers));

        LinearLayout g = card(page);
        g.addView(text("Truck at the gate", 21, INK, true));
        g.addView(text("The whole front or rear, with the number plate. The time is taken from the picture.", 15, MUTED, false));
        if (gate != null) g.addView(picture(gate));
        g.addView(button(gate == null ? "Photograph the truck" : "Photograph it again", gate == null, () -> photograph(GATE)));
        if (gate != null) g.addView(button(busy ? "Please wait" : "Send the picture", true, this::sendGate));
    }

    // ---------------------------------------------------------------- the page of the shop
    private void desk(LinearLayout page) {
        if (tab == TRUCKS) {
            sales(page);
            return;
        }
        LinearLayout a = card(page);
        a.addView(text("Bills", 21, INK, true));
        a.addView(text("One picture for each bill. Take as many as you like, then send them.", 15, MUTED, false));
        if (!bills.isEmpty()) {
            LinearLayout row = new LinearLayout(this);
            row.setPadding(0, dp(8), 0, 0);
            for (int k = Math.max(0, bills.size() - 4); k < bills.size(); k++) row.addView(picture(bills.get(k)));
            a.addView(row);
        }
        a.addView(button(bills.isEmpty() ? "Photograph a bill" : "Photograph another bill", bills.isEmpty(), () -> photograph(BILL)));
        a.addView(button("Or choose pictures", false, this::choose));
        if (!bills.isEmpty()) {
            a.addView(button(busy ? "Please wait" : "Send " + bills.size() + (bills.size() == 1 ? " bill" : " bills"), true, this::sendBills));
            a.addView(button("Take them away", false, () -> { bills = new ArrayList<>(); onceBills = ""; tell("", false); }));
        }

        LinearLayout l = card(page);
        l.addView(text("My shop", 21, INK, true));
        l.addView(text(summary.isEmpty() ? "Not looked at yet" : summary, 17, INK, false));
        l.addView(button("Look again", false, this::look));
    }

    private void sales(LinearLayout page) {
        LinearLayout s = card(page);
        s.addView(text("Sales of today", 21, INK, true));
        s.addView(text("As the customers paid, with GST. One entry for each GST rate.", 15, MUTED, false));
        int number = InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL;
        Spinner rate = choice("GST rate, in %", RATES, rateAt, s);
        EditText cash = field("In cash", "0", typed[0], number, s), upi = field("By UPI, card or bank", "0", typed[1], number, s), credit = field("On credit", "0", typed[2], number, s);
        s.addView(button(busy ? "Please wait" : "Enter the sales", true, () -> {
            final String c = cash.getText().toString(), u = upi.getText().toString(), d = credit.getText().toString(), r = (String) rate.getSelectedItem();
            typed[0] = c;
            typed[1] = u;
            typed[2] = d;
            rateAt = rate.getSelectedItemPosition();
            enter("The sales are entered.", () -> new Object[] {"kind", "sale", "rate", Double.valueOf(r), "cash", Sender.amount(c), "bank", Sender.amount(u), "credit", Sender.amount(d)});
        }));

        LinearLayout e = card(page);
        e.addView(text("Expense", 21, INK, true));
        Spinner what = choice("What for", COSTS, whatAt, e), way = choice("Paid with", new String[] {"Cash", "Bank or UPI"}, wayAt, e);
        EditText much = field("Amount", "0", typed[3], number, e);
        e.addView(button(busy ? "Please wait" : "Enter the expense", true, () -> {
            final String m = much.getText().toString(), w = (String) what.getSelectedItem(), by = way.getSelectedItemPosition() == 0 ? "cash" : "bank";
            typed[3] = m;
            whatAt = what.getSelectedItemPosition();
            wayAt = way.getSelectedItemPosition();
            enter("The expense is entered.", () -> new Object[] {"kind", "expense", "account", w, "way", by, "amount", Sender.amount(m)});
        }));
    }

    private interface Pairs { Object[] get() throws IOException; }

    private void enter(String done, Pairs values) {
        if (onceEntry.isEmpty()) onceEntry = UUID.randomUUID().toString();
        final String once = onceEntry, day = new java.text.SimpleDateFormat("yyyy-MM-dd", java.util.Locale.US).format(new java.util.Date());
        run("Sending", () -> {
            Object[] v = values.get(), all = java.util.Arrays.copyOf(v, v.length + 2);
            all[v.length] = "date";
            all[v.length + 1] = day;
            String server = kept.getString("server", ""), key = kept.getString("key", "");
            try {
                Sender.enter(server, key, once, all);
            } catch (Sender.Refused r) { // nothing was written, so the next try is a new entry
                onceEntry = "";
                throw r;
            }
            onceEntry = "";
            if ("sale".equals(v[1])) typed[0] = typed[1] = typed[2] = "";
            else typed[3] = "";
            summary = Sender.shop(server, key);
            return done;
        });
    }

    private void look() {
        run("Asking", () -> { summary = Sender.shop(kept.getString("server", ""), kept.getString("key", "")); return ""; });
    }

    private void sendBills() {
        final List<Uri> all = new ArrayList<>(bills);
        if (onceBills.isEmpty()) onceBills = UUID.randomUUID().toString();
        final String once = onceBills;
        run("Sending", () -> {
            Sender.send(kept.getString("server", ""), kept.getString("key", ""), "bills", open(all), "", once);
            runOnUiThread(() -> { bills = new ArrayList<>(); onceBills = ""; });
            return all.size() == 1 ? "The bill is with G2B. Patram reads it now." : "The bills are with G2B. Patram reads them now.";
        });
    }

    private void leave(LinearLayout page) {
        page.addView(button("Leave this server", false, () -> new AlertDialog.Builder(this).setMessage("Remove the key of this phone? To send again you need a new code.")
                .setPositiveButton("Leave", (d, w) -> { Watch.forget(this); kept.edit().remove("key").remove("role").commit(); Watch.plan(this); stopService(new Intent(this, WatchService.class)); summary = asked = ""; tab = SEND; tell("", false); }).setNegativeButton("Stay", null).show()));
    }

    // ---------------------------------------------------------------- pictures
    private void photograph(int what) {
        ContentValues v = new ContentValues();
        v.put(MediaStore.Images.Media.DISPLAY_NAME, "G2B_" + System.currentTimeMillis() + ".jpg");
        v.put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg");
        v.put(MediaStore.Images.Media.RELATIVE_PATH, "Pictures/G2B");
        pending = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, v);
        if (pending == null) {
            tell("There is no place for the picture on this phone", true);
            return;
        }
        Intent i = new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, pending);
        i.setClipData(ClipData.newRawUri("", pending));
        i.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        try {
            startActivityForResult(i, what);
        } catch (ActivityNotFoundException e) {
            forget();
            tell("There is no camera app on this phone", true);
        }
    }

    private void choose() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
        i.putExtra(Intent.EXTRA_MIME_TYPES, shop() ? new String[] {"image/jpeg", "image/png"} : new String[] {"image/jpeg", "image/png", "application/pdf"}).putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
        try {
            startActivityForResult(i, FILES);
        } catch (ActivityNotFoundException e) {
            tell("Files cannot be chosen on this phone", true);
        }
    }

    /** The empty picture that was prepared for the camera is removed again. */
    private void forget() {
        if (pending != null) getContentResolver().delete(pending, null, null);
        pending = null;
    }

    @Override
    protected void onActivityResult(int what, int result, Intent data) {
        super.onActivityResult(what, result, data);
        if (what == FILES) {
            if (result != RESULT_OK || data == null) return;
            ArrayList<Uri> chosen = new ArrayList<>();
            if (data.getClipData() != null) for (int k = 0; k < data.getClipData().getItemCount(); k++) chosen.add(data.getClipData().getItemAt(k).getUri());
            else if (data.getData() != null) chosen.add(data.getData());
            if (shop()) {
                bills.addAll(chosen);
                onceBills = "";
                tell("", false);
                return;
            }
            files = chosen;
            java.util.Arrays.fill(papers, null);
            oncePapers = "";
        } else if (result != RESULT_OK || pending == null) {
            forget();
            return;
        } else if (what == BILL) {
            bills.add(pending);
            onceBills = "";
        } else if (what == PHOTO) {
            papers[slot] = pending;
            files = new ArrayList<>();
            oncePapers = "";
        } else {
            gate = pending;
            onceGate = "";
        }
        pending = null;
        tell("", false);
    }

    // ---------------------------------------------------------------- sending
    private void sendPapers() {
        final List<Uri> all = new ArrayList<>(files);
        if (all.isEmpty()) for (int k = 0; k < 3; k++) {
            if (papers[k] == null) {
                tell("The picture of this paper is missing: " + PAPERS[k], true);
                return;
            }
            all.add(papers[k]);
        }
        if (oncePapers.isEmpty()) oncePapers = UUID.randomUUID().toString();
        final String once = oncePapers, about = note.trim(), truck = Watch.number(about) ? Watch.plain(about) : "";
        if (!truck.isEmpty()) askToRing();
        run("Sending", () -> {
            if (!truck.isEmpty()) Watch.before(this, truck);
            Sender.send(kept.getString("server", ""), kept.getString("key", ""), "papers", open(all), about, once);
            runOnUiThread(() -> { java.util.Arrays.fill(papers, null); files = new ArrayList<>(); note = ""; oncePapers = ""; });
            if (truck.isEmpty()) return "The papers are with G2B.";
            Watch.follow(this, truck, true);
            Watch.plan(this);
            runOnUiThread(() -> { if (shown) startForegroundService(new Intent(this, WatchService.class).putExtra(WatchService.TRUCK, truck)); });
            return "The papers are with G2B. This phone rings when " + truck + " is decided.";
        });
    }

    private void sendGate() {
        final List<Uri> one = new ArrayList<>();
        one.add(gate);
        if (onceGate.isEmpty()) onceGate = UUID.randomUUID().toString();
        final String once = onceGate;
        run("Sending", () -> {
            Sender.send(kept.getString("server", ""), kept.getString("key", ""), "gate", open(one), "", once);
            runOnUiThread(() -> { gate = null; onceGate = ""; });
            return "The picture of the truck is with G2B.";
        });
    }

    private List<Sender.Paper> open(List<Uri> all) throws IOException {
        List<Sender.Paper> out = new ArrayList<>();
        for (Uri u : all) {
            String name = "photo.jpg";
            try (Cursor c = getContentResolver().query(u, new String[] {OpenableColumns.DISPLAY_NAME}, null, null, null)) {
                if (c != null && c.moveToFirst() && c.getString(0) != null) name = c.getString(0);
            }
            try (InputStream in = getContentResolver().openInputStream(u)) {
                if (in == null) throw new IOException("A picture cannot be opened. Take it again");
                out.add(new Sender.Paper(name, Sender.bytes(in, MOST)));
            } catch (SecurityException e) {
                throw new IOException("A picture cannot be opened. Take it again");
            }
        }
        return out;
    }

    private interface Job { String go() throws IOException; }

    private void run(String doing, Job job) {
        if (busy) return;
        busy = true;
        tell(doing + "…", false);
        new Thread(() -> {
            String text;
            boolean failed = false;
            try {
                text = job.go();
            } catch (Sender.Refused e) {
                text = e.getMessage();
                failed = true;
                if (e.status == 401) kept.edit().remove("key").commit();
            } catch (IOException e) {
                failed = true;
                boolean ours = e.getClass() == IOException.class && e.getMessage() != null;
                text = ours ? e.getMessage() : "G2B cannot be reached. Is this phone in the same Wi-Fi? Nothing is lost: send again.";
            }
            final String last = text;
            final boolean wrong = failed;
            runOnUiThread(() -> { busy = false; tell(last, wrong); });
        }).start();
    }

    private void tell(String text, boolean wrong) {
        said = text;
        bad = wrong;
        if (isDestroyed()) return;
        show();
        if (!text.isEmpty()) status.announceForAccessibility(text);
    }

    // ---------------------------------------------------------------- parts
    private int dp(int x) {
        return Math.round(x * getResources().getDisplayMetrics().density);
    }

    private TextView text(String s, int size, int color, boolean strong) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(size);
        t.setTextColor(color);
        t.setPadding(0, dp(3), 0, dp(3));
        if (strong) t.setTypeface(Typeface.DEFAULT_BOLD);
        if (s.isEmpty()) t.setVisibility(View.GONE);
        return t;
    }

    private EditText field(String label, String hint, String value, int type, LinearLayout into) {
        TextView t = text(label, 16, INK, true);
        t.setPadding(0, dp(14), 0, 0);
        into.addView(t);
        EditText e = new EditText(this);
        e.setId(View.generateViewId());
        e.setHint(hint);
        e.setText(value);
        e.setTextSize(18);
        e.setTextColor(INK);
        e.setHintTextColor(Color.rgb(125, 135, 129));
        e.setInputType(type);
        e.setSingleLine(true);
        e.setMinHeight(dp(50));
        t.setLabelFor(e.getId());
        into.addView(e);
        return e;
    }

    private Spinner choice(String label, String[] options, int at, LinearLayout into) {
        TextView t = text(label, 16, INK, true);
        t.setPadding(0, dp(14), 0, 0);
        into.addView(t);
        Spinner s = new Spinner(this);
        s.setId(View.generateViewId());
        s.setMinimumHeight(dp(50));
        s.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, options));
        s.setSelection(at);
        t.setLabelFor(s.getId());
        into.addView(s);
        return s;
    }

    private Button button(String s, boolean main, Runnable act) {
        Button b = new Button(this);
        b.setText(s);
        b.setAllCaps(false);
        b.setTextSize(17);
        b.setTextColor(main ? Color.WHITE : GREEN);
        b.setMinHeight(dp(52));
        GradientDrawable d = new GradientDrawable();
        d.setCornerRadius(dp(8));
        d.setColor(main ? GREEN : Color.WHITE);
        d.setStroke(dp(1), GREEN);
        b.setBackground(d);
        b.setEnabled(!busy);
        b.setAlpha(busy ? 0.6f : 1f);
        b.setOnClickListener(v -> act.run());
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        p.topMargin = dp(12);
        b.setLayoutParams(p);
        return b;
    }

    private LinearLayout card(LinearLayout into) {
        LinearLayout c = new LinearLayout(this);
        c.setOrientation(LinearLayout.VERTICAL);
        c.setPadding(dp(16), dp(14), dp(16), dp(16));
        GradientDrawable d = new GradientDrawable();
        d.setColor(Color.WHITE);
        d.setCornerRadius(dp(10));
        d.setStroke(dp(1), Color.rgb(214, 220, 213));
        c.setBackground(d);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        p.topMargin = dp(16);
        into.addView(c, p);
        return c;
    }

    private ImageView picture(Uri u) {
        ImageView v = new ImageView(this);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(dp(56), dp(68));
        p.rightMargin = dp(12);
        v.setLayoutParams(p);
        v.setScaleType(ImageView.ScaleType.CENTER_CROP);
        v.setBackgroundColor(Color.rgb(233, 236, 231));
        if (u != null) try {
            Bitmap b = getContentResolver().loadThumbnail(u, new Size(dp(112), dp(136)), null);
            v.setImageBitmap(b);
            v.setContentDescription("Picture taken");
        } catch (IOException | SecurityException e) {
            v.setContentDescription("Picture taken, no preview");
        }
        return v;
    }
}
