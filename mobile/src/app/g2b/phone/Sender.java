package app.g2b.phone;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.URI;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Talks to the G2B server. Plain Java, so that tests/test_trips.py can run it on a computer without a phone. */
public final class Sender {
    /** One picture or PDF. */
    public static final class Paper {
        final String name;
        final byte[] data;

        public Paper(String name, byte[] data) {
            this.name = name;
            this.data = data;
        }
    }

    /** Its text is shown to the person. */
    public static final class Refused extends IOException {
        public final int status;

        Refused(int status, String text) {
            super(text);
            this.status = status;
        }
    }

    private Sender() { }

    /** "192.168.1.5:8100/" becomes "http://192.168.1.5:8100". Without encryption only a computer in the same network may be used. */
    public static String address(String typed) throws IOException {
        String t = typed.trim().replaceAll("/+$", "");
        if (!t.matches("(?i)https?://.*")) t = (t.matches("[\\d.]+(:\\d+)?") || t.startsWith("localhost") ? "http://" : "https://") + t;
        URI u;
        try {
            u = URI.create(t);
        } catch (IllegalArgumentException e) {
            throw new IOException("This is not an address. It looks like http://192.168.1.5:8100");
        }
        if (u.getHost() == null || u.getUserInfo() != null || (u.getPath() != null && !u.getPath().isEmpty())) throw new IOException("This is not an address. It looks like http://192.168.1.5:8100");
        if ("http".equalsIgnoreCase(u.getScheme())) {
            InetAddress a = InetAddress.getByName(u.getHost());
            if (!a.isSiteLocalAddress() && !a.isLoopbackAddress()) throw new IOException("Outside your own network the address must begin with https://");
        }
        return t;
    }

    /** Joins this phone with a code from User Management, Mobile Devices. Returns {key, company, role}; the role is "transport", "staff" or "shop". */
    public static String[] join(String server, String code, String name) throws IOException {
        return join(server, code, name, "staff");
    }

    /** The role counts only without a code, at a server that was started for a test (--phone-open). */
    public static String[] join(String server, String code, String name, String role) throws IOException {
        String body = "{\"code\":" + quoted(code) + ",\"name\":" + quoted(name) + ",\"role\":" + quoted(role) + "}";
        String got = post(server + "/api/phone/join", null, "application/json", body.getBytes(StandardCharsets.UTF_8));
        String key = field(got, "key");
        if (key == null) throw new IOException("This address is not a G2B server");
        String company = field(got, "company");
        return new String[] {key, company == null ? "" : company, "shop".equals(field(got, "role")) ? "shop" : "staff".equals(field(got, "role")) ? "staff" : "transport"};
    }

    /** what: "papers" or "gate" from the transport side, "bills" from the shop. once: the same text when the same pictures are sent again, so that they are never taken twice. */
    public static void send(String server, String key, String what, List<Paper> papers, String note, String once) throws IOException {
        String line = "g2b" + UUID.randomUUID().toString().replace("-", "");
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        Map<String, String> fields = new LinkedHashMap<>();
        fields.put("key", once);
        if ("papers".equals(what)) fields.put("note", note);
        for (Map.Entry<String, String> f : fields.entrySet())
            out.write(("--" + line + "\r\nContent-Disposition: form-data; name=\"" + f.getKey() + "\"\r\n\r\n" + f.getValue().replaceAll("[\\r\\n]+", " ") + "\r\n").getBytes(StandardCharsets.UTF_8));
        for (Paper p : papers) {
            out.write(("--" + line + "\r\nContent-Disposition: form-data; name=\"files\"; filename=\"" + p.name.replaceAll("[\\r\\n\"\\\\]+", "_") + "\"\r\nContent-Type: application/octet-stream\r\n\r\n").getBytes(StandardCharsets.UTF_8));
            out.write(p.data);
            out.write("\r\n".getBytes(StandardCharsets.UTF_8));
        }
        out.write(("--" + line + "--\r\n").getBytes(StandardCharsets.UTF_8));
        post(server + "/api/phone/" + what, key, "multipart/form-data; boundary=" + line, out.toByteArray());
    }

    /** Sales or an expense of the shop. The values are numbers or texts, as pairs of name and value. */
    public static void enter(String server, String key, String once, Object... pairs) throws IOException {
        StringBuilder b = new StringBuilder("{\"once\":" + quoted(once));
        for (int k = 0; k + 1 < pairs.length; k += 2) b.append(",").append(quoted((String) pairs[k])).append(":").append(pairs[k + 1] instanceof Number ? pairs[k + 1].toString() : quoted((String) pairs[k + 1]));
        post(server + "/api/phone/entry", key, "application/json", b.append("}").toString().getBytes(StandardCharsets.UTF_8));
    }

    /** The few numbers that the owner of the shop may see on the phone. */
    public static String shop(String server, String key) throws IOException {
        String said = field(post(server + "/api/phone/shop", key, null, null), "say");
        return said == null ? "" : said;
    }

    /** What was decided about the papers of a truck; without a number: of the newest trucks, for the staff of the company only. */
    public static String trucks(String server, String key, String vehicle) throws IOException {
        String said = field(post(server + "/api/phone/trucks?vehicle=" + java.net.URLEncoder.encode(vehicle, "UTF-8"), key, null, null), "say");
        return said == null ? "" : said;
    }

    /** One answer for a person who is logged in on this phone; it only reads. */
    static String page(String server, String cookie, String path) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(server + path).openConnection();
        try {
            c.setConnectTimeout(15000);
            c.setReadTimeout(60000);
            c.setInstanceFollowRedirects(false); // the login goes to this server and to no other
            c.setRequestProperty("Cookie", cookie);
            int status = c.getResponseCode();
            InputStream in = status >= 400 ? c.getErrorStream() : c.getInputStream();
            String text = in == null ? "" : new String(bytes(in, 20_000_000), StandardCharsets.UTF_8);
            if (status < 200 || status >= 300) throw new Refused(status, "The server answered with status " + status);
            return text;
        } finally {
            c.disconnect();
        }
    }

    /** "1,250.50" -> 1250.5; an empty field is 0. */
    public static double amount(String typed) throws IOException {
        String t = typed.replaceAll("[,\\s\u20b9]", "");
        if (t.isEmpty()) return 0;
        if (!t.matches("\\d{1,9}(\\.\\d{1,2})?")) throw new IOException("This is not an amount: " + typed);
        return Double.parseDouble(t);
    }

    /** body null: only ask (GET). */
    private static String post(String url, String key, String type, byte[] body) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        try {
            c.setConnectTimeout(15000);
            c.setReadTimeout(120000);
            c.setInstanceFollowRedirects(false); // the key goes to this server and to no other
            if (body != null) {
                c.setRequestMethod("POST");
                c.setDoOutput(true);
                c.setRequestProperty("Content-Type", type);
                c.setFixedLengthStreamingMode(body.length);
            }
            if (key != null) c.setRequestProperty("Authorization", "Bearer " + key);
            if (body != null) try (OutputStream o = c.getOutputStream()) {
                o.write(body);
            }
            int status = c.getResponseCode();
            String text = read(status >= 400 ? c.getErrorStream() : c.getInputStream());
            if (status < 200 || status >= 300) {
                String why = field(text, "detail");
                throw new Refused(status, why != null ? why : status == 401 ? "This phone is not joined. Make a code in G2B under User Management, Mobile Devices" : "The server answered with status " + status);
            }
            return text;
        } finally {
            c.disconnect();
        }
    }

    public static String read(InputStream in) throws IOException {
        return in == null ? "" : new String(bytes(in, 1 << 20), StandardCharsets.UTF_8);
    }

    public static byte[] bytes(InputStream in, int most) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] part = new byte[65536];
        for (int n; (n = in.read(part)) > 0; ) {
            out.write(part, 0, n);
            if (out.size() > most) throw new IOException("This file is larger than " + most / 1000000 + " MB");
        }
        return out.toByteArray();
    }

    static String quoted(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (char c : s.toCharArray()) {
            if (c == '"' || c == '\\') b.append('\\').append(c);
            else if (c < 32 || c > 126) b.append(String.format("\\u%04x", (int) c));
            else b.append(c);
        }
        return b.append('"').toString();
    }

    /** One text field of a flat JSON answer. */
    static String field(String json, String name) {
        Matcher m = Pattern.compile("\"" + name + "\"\\s*:\\s*\"((?:[^\"\\\\]|\\\\.)*)\"").matcher(json);
        if (!m.find()) return null;
        StringBuilder b = new StringBuilder();
        String t = m.group(1);
        for (int i = 0; i < t.length(); i++) {
            char c = t.charAt(i);
            if (c != '\\') b.append(c);
            else if (t.charAt(++i) == 'u' && i + 4 < t.length()) {
                b.append((char) Integer.parseInt(t.substring(i + 1, i + 5), 16));
                i += 4;
            } else b.append(t.charAt(i) == 'n' ? '\n' : t.charAt(i));
        }
        return b.toString();
    }
}
