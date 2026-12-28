package app.g2b.phone;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.net.Uri;
import android.webkit.CookieManager;
import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Asks the server now and then, and rings when something was decided or waits for an approval. The server sends nothing by itself, so the phone has to ask. */
final class Watch {
    static final int LINE = 1; // the quiet line while the phone keeps asking (WatchService)
    private static final int JOB = 7, GREEN = Color.rgb(20, 82, 58);
    private static final String LOUD = "decisions", QUIET = "watching", COOKIE = "g2b_session=";

    private Watch() { }

    static SharedPreferences kept(Context c) {
        return c.getSharedPreferences("g2b", Context.MODE_PRIVATE);
    }

    static String plain(String number) {
        return number.toUpperCase(java.util.Locale.US).replaceAll("[^A-Z0-9]", "");
    }

    /** Looks like the number of a vehicle, so the server can be asked about it. */
    static boolean number(String typed) {
        return plain(typed).matches("(?=.*\\d)[A-Z0-9]{6,11}");
    }

    // ---------------------------------------------------------------- the trucks that are followed
    static List<String> followed(Context c) {
        List<String> out = new ArrayList<>();
        for (String v : kept(c).getString("followed", "").split(" ")) if (!v.isEmpty()) out.add(v);
        return out;
    }

    static void follow(Context c, String number, boolean on) {
        Set<String> all = new LinkedHashSet<>();
        if (on) all.add(plain(number)); // the newest one first
        for (String v : followed(c)) if (!v.equals(plain(number)) && all.size() < 12) all.add(v);
        SharedPreferences.Editor e = kept(c).edit().putString("followed", String.join(" ", all));
        if (!on) e.remove("say:" + plain(number));
        e.commit();
    }

    static String said(Context c, String number) {
        return kept(c).getString("say:" + number, "");
    }

    /** What waits for the person who is logged in, as it was at the last look: sign, title, text, path. */
    static List<String[]> waiting(Context c) {
        List<String[]> out = new ArrayList<>();
        try {
            JSONArray a = new JSONArray(kept(c).getString("waiting", "[]"));
            for (int k = 0; k < a.length(); k++) {
                JSONArray x = a.getJSONArray(k);
                out.add(new String[] {x.getString(0), x.getString(1), x.getString(2), x.getString(3)});
            }
        } catch (JSONException e) {
            return new ArrayList<>();
        }
        return out;
    }

    static String cookie(Context c) {
        String server = kept(c).getString("server", ""), all = server.isEmpty() ? null : CookieManager.getInstance().getCookie(server);
        return all != null && all.contains(COOKIE) ? all : "";
    }

    static boolean loggedIn(Context c) {
        return kept(c).getBoolean("in", false);
    }

    // ---------------------------------------------------------------- one look at the server
    /** ring: show what is new as a notification. Call it on a thread of its own. */
    static synchronized void check(Context c, boolean ring) throws IOException {
        SharedPreferences p = kept(c);
        String server = p.getString("server", ""), key = p.getString("key", ""), role = p.getString("role", "");
        if (server.isEmpty()) return;
        Map<String, String> known = known(p);
        List<News.Item> news = new ArrayList<>();
        SharedPreferences.Editor e = p.edit();
        try {
            if (!key.isEmpty() && !role.equals("shop")) {
                for (String v : followed(c)) {
                    String said = Sender.trucks(server, key, v);
                    e.putString("say:" + v, said);
                    news.addAll(News.fresh(known, News.trucks(said), known.put("base:" + v, "1") != null));
                }
                if (role.equals("staff")) {
                    String said = Sender.trucks(server, key, "");
                    e.putString("newest", said);
                    news.addAll(News.fresh(known, News.trucks(said), known.put("base:staff", "1") != null));
                }
            }
            String cookie = cookie(c);
            if (!cookie.isEmpty()) try {
                List<News.Item> now = News.account(server, cookie);
                boolean loud = known.put("base:account", "1") != null;
                List<News.Item> own = News.fresh(known, now, loud);
                if (!key.isEmpty() && !role.equals("shop")) own.removeIf(i -> i.key.startsWith("pass:")); // told already from the side of the truck
                news.addAll(own);
                JSONArray open = new JSONArray();
                for (News.Item i : now) if (i.waits()) open.put(new JSONArray().put(i.sign).put(i.title).put(i.text).put(i.path));
                e.putString("waiting", open.toString()).putBoolean("in", true);
            } catch (Sender.Refused r) {
                if (r.status != 401) throw r;
                ended(c, e, ring);
            } else ended(c, e, ring);
        } finally { // what was heard is kept, also when a later question failed
            e.putString("known", new JSONObject(known).toString()).commit();
            if (ring) for (News.Item i : news) note(c, i, !i.key.startsWith("truck:"));
        }
    }

    private static void ended(Context c, SharedPreferences.Editor e, boolean ring) {
        if (loggedIn(c) && ring) note(c, new News.Item("login", "", News.LOOK, "Log in again", "Your login of G2B has ended. Approvals ring again after you log in.", ""), true);
        e.putBoolean("in", false).remove("waiting");
    }

    /** The trucks of today are known before new papers are sent, so only the new decision rings. */
    static synchronized void before(Context c, String number) {
        try {
            SharedPreferences p = kept(c);
            Map<String, String> known = known(p);
            String said = Sender.trucks(p.getString("server", ""), p.getString("key", ""), number);
            News.fresh(known, News.trucks(said), false);
            known.put("base:" + plain(number), "1");
            p.edit().putString("known", new JSONObject(known).toString()).putString("say:" + plain(number), said).commit();
        } catch (IOException e) {
            // the sending says it if the server cannot be reached
        }
    }

    private static Map<String, String> known(SharedPreferences p) {
        Map<String, String> out = new HashMap<>();
        try {
            JSONObject o = new JSONObject(p.getString("known", "{}"));
            for (java.util.Iterator<String> k = o.keys(); k.hasNext(); ) {
                String name = k.next();
                out.put(name, o.getString(name));
            }
        } catch (JSONException e) {
            out.clear();
        }
        return out;
    }

    /** Another server or a removed phone: nothing of the old one is kept. */
    static void forget(Context c) {
        SharedPreferences p = kept(c);
        SharedPreferences.Editor e = p.edit().remove("known").remove("followed").remove("newest").remove("waiting").remove("in");
        for (String k : p.getAll().keySet()) if (k.startsWith("say:")) e.remove(k);
        e.commit();
    }

    // ---------------------------------------------------------------- notifications
    static void channels(Context c) {
        NotificationManager m = c.getSystemService(NotificationManager.class);
        NotificationChannel loud = new NotificationChannel(LOUD, "Decisions and approvals", NotificationManager.IMPORTANCE_HIGH), quiet = new NotificationChannel(QUIET, "Waiting for a decision", NotificationManager.IMPORTANCE_LOW);
        loud.setDescription("A truck may drive or not, or a payment waits for you");
        loud.enableVibration(true);
        m.createNotificationChannel(loud);
        m.createNotificationChannel(quiet);
    }

    private static void note(Context c, News.Item i, boolean page) {
        channels(c);
        Intent to = page ? new Intent(c, DeskActivity.class).putExtra(DeskActivity.SERVER, kept(c).getString("server", "")).putExtra(DeskActivity.PATH, i.path) : new Intent(c, MainActivity.class).putExtra(MainActivity.TAB, MainActivity.TRUCKS);
        to.setData(Uri.parse("g2b:" + i.key)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        Notification n = new Notification.Builder(c, LOUD).setSmallIcon(R.drawable.bell).setColor(i.sign.equals(News.STOP) ? Color.rgb(160, 38, 30) : GREEN).setContentTitle(i.title).setContentText(i.text)
                .setStyle(new Notification.BigTextStyle().bigText(i.text)).setAutoCancel(true).setCategory(Notification.CATEGORY_STATUS).setVisibility(Notification.VISIBILITY_PRIVATE)
                .setContentIntent(PendingIntent.getActivity(c, 0, to, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE)).build();
        c.getSystemService(NotificationManager.class).notify(i.key, 2, n);
    }

    static Notification line(Context c, String text) {
        channels(c);
        PendingIntent open = PendingIntent.getActivity(c, 0, new Intent(c, MainActivity.class).putExtra(MainActivity.TAB, MainActivity.TRUCKS), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        PendingIntent stop = PendingIntent.getService(c, 1, new Intent(c, WatchService.class).setAction(WatchService.STOP), PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Builder(c, QUIET).setSmallIcon(R.drawable.bell).setColor(GREEN).setContentTitle("G2B is watching").setContentText(text).setOngoing(true).setContentIntent(open)
                .addAction(new Notification.Action.Builder(null, "Stop", stop).build()).build();
    }

    // ---------------------------------------------------------------- the look every 15 minutes, also after a restart of the phone
    static void plan(Context c) {
        JobScheduler s = c.getSystemService(JobScheduler.class);
        SharedPreferences p = kept(c);
        boolean wanted = !p.getString("server", "").isEmpty() && (!p.getString("key", "").isEmpty() && !p.getString("role", "").equals("shop") || p.getBoolean("in", false));
        if (!wanted) s.cancel(JOB);
        else if (s.getPendingJob(JOB) == null) s.schedule(new JobInfo.Builder(JOB, new ComponentName(c, WatchJob.class)).setPeriodic(15 * 60_000L).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true).build());
    }
}
