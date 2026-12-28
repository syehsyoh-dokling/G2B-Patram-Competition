package app.g2b.phone;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * What a person has to hear about: a decision about a truck, an approval that waits. It asks the server and compares with what was known; it decides nothing.
 * No class of Android is used here, so it can be tried on a computer.
 */
final class News {
    static final String GO = "go", STOP = "stop", LOOK = "look", DONE = "done", OLD = "old";

    static final class Item {
        final String key, state, sign, title, text, path; // state: a new one is news. sign: GO, STOP, LOOK, DONE, or OLD for nothing to do

        Item(String key, String state, String sign, String title, String text, String path) {
            this.key = key;
            this.state = state;
            this.sign = sign;
            this.title = title;
            this.text = text;
            this.path = path;
        }

        /** Somebody has to act on it. */
        boolean waits() {
            return sign.equals(STOP) || sign.equals(LOOK);
        }
    }

    private News() { }

    private static final Pattern HEAD = Pattern.compile("(.*) \\((TX-\\d+)\\)");

    /** The answer of /api/phone/trucks: blocks of two lines, "MH19DA2278 (TX-000001)" and what was decided. */
    static List<Item> trucks(String said) {
        List<Item> out = new ArrayList<>();
        for (String block : said.split("\n\n")) {
            String[] line = block.split("\n", 2);
            Matcher m = HEAD.matcher(line[0]);
            if (line.length < 2 || !m.matches()) continue;
            boolean here = line[1].contains("Arrived "), go = line[1].startsWith("GO"), hold = line[1].startsWith("HOLD");
            String title = m.group(1) + (go ? here ? ": arrived" : ": GO, the truck may drive" : hold ? ": HOLD, do not drive" : ": a person is looking");
            out.add(new Item("truck:" + m.group(2), (go ? "GO" : hold ? "HOLD" : "PERSON") + (here ? " here" : ""), go ? here ? DONE : GO : hold ? STOP : LOOK, title, line[1] + " (" + m.group(2) + ")", ""));
        }
        return out;
    }

    /** What waits for the person who is logged in. A part that belongs to another account is left out; an ended login is thrown as 401. */
    static List<Item> account(String server, String cookie) throws IOException {
        List<Item> out = new ArrayList<>();
        try {
            for (JSONObject r : list(ask(server, cookie, "/api/payments/v1/records"))) payment(r, out);
            java.util.Set<Integer> told = new java.util.HashSet<>(); // a trip that is checked before the drive stands in both lists
            for (JSONObject p : list(ask(server, cookie, "/api/passes/v1/passes"))) {
                pass(p, out);
                if (text(p, "arrived").isEmpty()) told.add(p.optInt("record"));
            }
            for (JSONObject t : list(ask(server, cookie, "/api/trucks/v1/records"))) {
                String said = text(t, "decision").isEmpty() ? text(t, "outcome") : text(t, "decision");
                boolean open = !told.contains(t.optInt("id")) && text(t, "state").equals("ready") && text(t, "decision").isEmpty() && (said.equals("HOLD") || said.equals("PERSON"));
                out.add(new Item("papers:" + t.optInt("id"), text(t, "state") + " " + said, !open ? OLD : said.equals("HOLD") ? STOP : LOOK, said.equals("HOLD") ? "Truck on hold" : "Truck papers need a person",
                        said.equals("HOLD") ? "The papers or the number plate do not agree." : "A value was not read with certainty. Compare it with the picture.", "#/gate"));
            }
            for (JSONObject x : list(ask(server, cookie, "/api/inbox/v1/items"))) {
                String s = text(x, "state"), from = text(x, "name").isEmpty() ? text(x, "sender") : text(x, "name");
                boolean open = s.equals("ready") || s.equals("unclear");
                out.add(new Item("inbox:" + x.optInt("id"), open ? s : "gone", open ? LOOK : OLD, s.equals("unclear") ? "Say what these papers are for" : "Papers came in", join(from, text(x, "subject")), "#/inbox"));
            }
            String found = ask(server, cookie, "/api/library/v1/matches");
            for (JSONObject f : list(found.isEmpty() ? "" : new JSONObject(found).optJSONArray("found") + "")) {
                boolean open = f.optBoolean("stop") && f.isNull("accepted");
                out.add(new Item("price:" + text(f, "key"), open ? "open" : "accepted", open ? STOP : OLD, "Price does not fit, payment stopped", text(f, "text"), "#/tx/" + text(f, "txn")));
            }
            String room = ask(server, cookie, "/api/waiting");
            for (JSONObject t : list(room.isEmpty() ? "" : new JSONObject(room).optJSONArray("trucks") + "")) {
                String s = text(t, "state");
                boolean open = s.equals("late") || s.equals("choose");
                out.add(new Item("gate:" + t.optInt("id"), s, open ? LOOK : OLD, "Truck at the gate without papers", (text(t, "plate").isEmpty() ? "Number not read" : text(t, "plate")) + ". Photograph the papers the driver carries.", "#/camera"));
            }
        } catch (JSONException e) {
            throw new IOException("This address is not a G2B server");
        }
        return out;
    }

    private static void payment(JSONObject r, List<Item> out) {
        JSONObject bill = r.optJSONObject("bill"), result = r.optJSONObject("result");
        String s = text(r, "state"), said = result == null ? "" : text(result, "outcome"), due = result == null ? "" : day(text(result, "due"));
        if (bill == null) return;
        String what = join(text(bill, "supplier_name").isEmpty() ? "Supplier not known" : text(bill, "supplier_name"), rupees(bill.optDouble("grand_total", 0))), txn = text(bill, "txn");
        String path = txn.isEmpty() ? "#/payments" : "#/tx/" + txn, by = due.isEmpty() ? "" : ". Last day: " + due, title, sign;
        if (s.equals("ready")) {
            sign = said.equals("READY") ? LOOK : said.equals("HOLD") ? STOP : LOOK;
            title = said.equals("READY") ? "Approve a payment" : said.equals("HOLD") ? "Payment on hold, do not pay" : "Check before paying";
        } else if (s.equals("approved")) {
            sign = LOOK;
            title = "Approved, not sent yet";
        } else if (s.equals("returned")) {
            sign = STOP;
            title = "The bank sent the money back";
        } else if (s.equals("paid")) {
            sign = DONE;
            title = "Paid";
            by = "";
        } else {
            sign = OLD;
            title = "";
        }
        out.add(new Item("pay:" + r.optInt("id"), s + " " + said, sign, title, what + by, path));
    }

    private static void pass(JSONObject p, List<Item> out) {
        String said = text(p, "outcome"), truck = text(p, "vehicle").isEmpty() ? "Number not read" : text(p, "vehicle"), txn = text(p, "txn"), until = day(text(p, "until"));
        boolean here = !text(p, "arrived").isEmpty(), go = said.equals("GO");
        out.add(new Item("pass:" + txn, said + (here ? " here" : ""), here ? DONE : go ? GO : said.equals("HOLD") ? STOP : LOOK,
                truck + (here ? ": arrived" : go ? ": go-ahead given" : said.equals("HOLD") ? ": no go-ahead" : ": a person has to look"), txn + (go && !until.isEmpty() ? ". E-way bill valid until " + until : ""), go ? "#/passes" : "#/tx/" + txn));
    }

    /** What is new. known (key -> state) is brought up to date. Things that are seen for the first time count only if loud, so that a new phone does not ring for old work. */
    static List<Item> fresh(Map<String, String> known, List<Item> now, boolean loud) {
        List<Item> out = new ArrayList<>();
        for (Item i : now) {
            String before = known.put(i.key, i.state);
            if (i.state.equals(before) || before == null && (!loud || i.sign.equals(DONE))) continue;
            if (!i.sign.equals(OLD)) out.add(i);
        }
        return out;
    }

    // ---------------------------------------------------------------- small helps
    /** Nothing if this belongs to another account, or if a module is not running. */
    private static String ask(String server, String cookie, String path) throws IOException {
        try {
            return Sender.page(server, cookie, path);
        } catch (Sender.Refused e) {
            if (e.status == 403 || e.status == 404 || e.status >= 500) return "";
            throw e;
        }
    }

    private static List<JSONObject> list(String json) throws JSONException {
        List<JSONObject> out = new ArrayList<>();
        if (json.isEmpty() || json.equals("null")) return out;
        JSONArray a = new JSONArray(json);
        for (int k = 0; k < a.length(); k++) if (a.optJSONObject(k) != null) out.add(a.optJSONObject(k));
        return out;
    }

    private static String text(JSONObject o, String name) {
        return o.isNull(name) ? "" : o.optString(name, "");
    }

    private static String join(String a, String b) {
        return a.isEmpty() ? b : b.isEmpty() ? a : a + ", " + b;
    }

    private static final String[] MONTHS = {"January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"};

    static String day(String iso) {
        if (!iso.matches("\\d{4}-\\d\\d-\\d\\d.*")) return "";
        int m = Integer.parseInt(iso.substring(5, 7));
        return m < 1 || m > 12 ? "" : Integer.parseInt(iso.substring(8, 10)) + " " + MONTHS[m - 1] + " " + iso.substring(0, 4);
    }

    /** 118582.92 -> "₹1,18,582.92" */
    static String rupees(double x) {
        String t = String.format(java.util.Locale.US, "%.2f", Math.abs(x)), whole = t.substring(0, t.length() - 3), tail = t.substring(t.length() - 3);
        String end = whole.length() > 3 ? "," + whole.substring(whole.length() - 3) : whole, front = whole.length() > 3 ? whole.substring(0, whole.length() - 3) : "";
        return (x < 0 ? "-" : "") + "\u20b9" + front.replaceAll("(\\d)(?=(\\d\\d)+$)", "$1,") + end + tail;
    }
}
