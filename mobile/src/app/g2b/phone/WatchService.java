package app.g2b.phone;

import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.os.IBinder;
import android.os.PowerManager;
import android.os.SystemClock;
import java.io.IOException;

/**
 * Asks every 20 seconds, with a line among the notifications while it does. It starts when papers were sent, and ends with the decision or after two hours;
 * or a person switches it on for a shift, for at most twelve hours.
 */
public class WatchService extends Service {
    static final String STOP = "stop", SHIFT = "shift", TRUCK = "truck";
    private static final long PAUSE = 20_000, HOUR = 3_600_000;
    static volatile boolean running, shift;

    private Thread asking;
    private PowerManager.WakeLock awake;
    private volatile long until;
    private volatile String truck = "", before = "";

    @Override
    public int onStartCommand(Intent i, int flags, int id) {
        if (i == null || STOP.equals(i.getAction())) {
            stopSelf();
            return START_NOT_STICKY;
        }
        if (i.getBooleanExtra(SHIFT, false)) shift = true;
        else {
            truck = i.getStringExtra(TRUCK) == null ? "" : i.getStringExtra(TRUCK);
            before = newest(truck);
        }
        until = SystemClock.elapsedRealtime() + (shift ? 12 : 2) * HOUR;
        startForeground(Watch.LINE, Watch.line(this, shift ? "Decisions and approvals ring at once" : "Papers of " + truck + " are with G2B. The decision rings here."));
        if (awake == null) {
            awake = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "g2b:watch");
            awake.setReferenceCounted(false);
        }
        awake.acquire(until - SystemClock.elapsedRealtime());
        if (asking == null) {
            running = true;
            (asking = new Thread(this::ask)).start();
        }
        return START_NOT_STICKY;
    }

    /** The first line of what is known about this truck names its newest trip. */
    private String newest(String v) {
        String said = Watch.said(this, v);
        return said.isEmpty() ? "" : said.split("\n", 2)[0];
    }

    private void ask() {
        Context c = getApplicationContext();
        while (running && SystemClock.elapsedRealtime() < until) {
            try {
                Watch.check(c, true);
            } catch (IOException e) {
                // out of the network for a while: ask again
            }
            String now = Watch.said(c, truck);
            if (!shift && !truck.isEmpty() && now.contains("(TX-") && !newest(truck).equals(before) && !now.split("\n\n", 2)[0].contains("A person is looking")) break; // decided
            try {
                Thread.sleep(PAUSE);
            } catch (InterruptedException e) {
                break;
            }
        }
        stopSelf();
    }

    @Override
    public void onDestroy() {
        running = shift = false;
        if (asking != null) asking.interrupt();
        if (awake != null && awake.isHeld()) awake.release();
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent i) {
        return null;
    }
}
