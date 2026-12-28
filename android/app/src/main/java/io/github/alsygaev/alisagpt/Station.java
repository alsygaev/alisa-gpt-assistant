package io.github.alsygaev.alisagpt;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.Proxy;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Native HTTP API, revision 14. Only explicitly named data can reach the UI. */
final class Station {
    static final String[] VOICES = {"breeze","cove","ember","fathom","glimmer","juniper","maple","orbit","vale"};
    static final String[] STYLES = {"rainbow","red","blue","green","purple","white","pulse-red","pulse-blue",
            "pulse-green","pulse-purple","pulse-white","off"};
    static final String[] LIGHTS = {"Радуга","Красная","Синяя","Зелёная","Фиолетовая","Белая",
            "Пульс · красная","Пульс · синяя","Пульс · зелёная","Пульс · фиолетовая","Пульс · белая","Выключена"};
    static final String[] COUNTERS = {"microphone_frames","microphone_nonzero","microphone_read_errors",
            "muted_frames","sent","received","audible_blocks"};
    static final String[] FLAGS = {"microphone_bound","channel_open","open_cue_played"};
    static final String[] NATIVE = {"focus_ready","native_state","commands"};
    static final long TTL = 30L * 24 * 60 * 60 * 1000;

    static boolean local(String host) {
        if ("127.0.0.1".equals(host)) return true; // Explicit local forwarding to the owner’s panel.
        if (host == null || !host.matches("(0|[1-9][0-9]{0,2})(\\.(0|[1-9][0-9]{0,2})){3}")) return false;
        String[] parts = host.split("\\.");
        for (String part : parts) if (Integer.parseInt(part) > 255) return false;
        int second = Integer.parseInt(parts[1]);
        return parts[0].equals("10") || (parts[0].equals("192") && second == 168)
                || (parts[0].equals("172") && second >= 16 && second <= 31);
    }

    static boolean titleValid(String s) {
        return s != null && !s.trim().isEmpty() && s.getBytes(StandardCharsets.UTF_8).length <= 120
                && !s.matches("(?s).*\\p{Cntrl}.*");
    }

    static String error(String code) {
        switch (code) {
            case "": return "";
            case "voice_daily_limit_reached": return "Лимит Voice на сегодня исчерпан.";
            case "voice_session_ended": return "Сервис завершил разговор.";
            case "login_required": return "Войдите в ChatGPT через мастер на компьютере.";
            case "no_previous_chat": return "Предыдущего чата пока нет.";
            case "chat_limit": return "Достигнут предел в 64 чата.";
            case "chat_account_mismatch": return "Этот чат принадлежит другому аккаунту.";
            case "native_focus_not_ready": return "Станция пока занята. Повторите позже.";
            case "station_agent_unavailable": return "Агент Станции недоступен. Проверьте режим Native.";
            case "microphone_setup_failed":
            case "microphone_bind_failed": return "Микрофон Станции недоступен.";
            case "voice_signaling_browser_challenge_403": return "Завершите проверку браузера на компьютере.";
            case "voice_signaling_html_403":
            case "voice_signaling_upstream_403": return "Voice отклонил подключение. Проверьте сеть и вход.";
            case "voice_server_internal_error":
            case "voice_server_error":
            case "voice_server_upstream_error": return "Ошибка сервиса Voice. Попробуйте позже.";
            default: return "Сбой разговора. Проверьте состояние Станции.";
        }
    }

    static final class Chat {
        final String id, title;
        final boolean confirmed;
        Chat(String id, String title, boolean confirmed) {
            this.id=id; this.title=title; this.confirmed=confirmed;
        }
    }

    static final class Status {
        String phase, voice, led, selected, previous, message;
        boolean loggedIn, agent;
        final List<Chat> chats = new ArrayList<>();
        final Map<String,String> metrics = new LinkedHashMap<>();

        Chat find(String id) {
            for (Chat c : chats) if (c.id.equals(id)) return c;
            return null;
        }
        boolean inCall() { return "connecting".equals(phase) || "active".equals(phase); }

        private void numbers(JSONObject obj, String[] names) {
            if (obj == null) return;
            for (String key : names) {
                Object value = obj.opt(key);
                if (value instanceof Integer || value instanceof Long) metrics.put(key, value.toString());
            }
        }

        static Status parse(JSONObject obj) throws JSONException {
            Status result = new Status();
            result.phase = obj.getString("phase");
            if (!Arrays.asList("idle","connecting","active","stopping").contains(result.phase))
                throw new JSONException("phase");
            result.message = error(obj.optString("error",""));
            result.agent = Boolean.TRUE.equals(obj.opt("agent_connected"));
            result.loggedIn = Boolean.TRUE.equals(obj.opt("login_saved"));
            JSONObject prefs = obj.getJSONObject("settings");
            result.selected = prefs.optString("selected","");
            result.previous = prefs.optString("previous","");
            result.voice = allowed(prefs.optString("voice"), VOICES);
            result.led = allowed(obj.optString("led_style"), STYLES);
            JSONArray rows = prefs.getJSONArray("chats");
            if (rows.length() > 64) throw new JSONException("chat limit");
            for (int i=0; i<rows.length(); i++) {
                JSONObject chat = rows.getJSONObject(i);
                String id = chat.getString("id"), name = chat.getString("title");
                if (!id.matches("[A-Za-z0-9_-]{1,100}") || result.find(id) != null)
                    throw new JSONException("chat id");
                result.chats.add(new Chat(id, titleValid(name) ? name : "Чат " + (i+1),
                        Boolean.TRUE.equals(chat.opt("confirmed"))));
            }
            JSONObject audio = obj.optJSONObject("audio");
            if (audio == null || audio.length()==0) audio = obj.optJSONObject("last_call");
            result.numbers(audio, COUNTERS);
            result.numbers(obj.optJSONObject("native"), NATIVE);
            if (audio != null) for (String key : FLAGS)
                if (audio.opt(key) instanceof Boolean) result.metrics.put(key, audio.getBoolean(key) ? "Да" : "Нет");
            return result;
        }
    }

    static String allowed(String value, String[] choices) {
        return Arrays.asList(choices).contains(value) ? value : "";
    }

    static JSONObject command(String action, String arg, String title) throws JSONException {
        JSONObject data = new JSONObject().put("action", action);
        switch (action) {
            case "open": case "close": case "new": case "previous": return data;
            case "select": case "rename":
                if (!arg.matches("[A-Za-z0-9_-]{1,100}")) break;
                if ("rename".equals(action)) {
                    if (!titleValid(title)) break;
                    data.put("title",title);
                }
                return data.put("chat_id",arg);
            case "voice": if (!allowed(arg,VOICES).isEmpty()) return data.put("voice",arg); break;
            case "led": if (!allowed(arg,STYLES).isEmpty()) return data.put("style",arg); break;
        }
        throw new IllegalArgumentException("Invalid command");
    }

    static final class Failure extends IOException {
        final int code;
        Failure(int code) { super("HTTP " + code); this.code = code; }
    }

    interface Transport {
        HttpURLConnection connect(URL url) throws IOException;
    }
    private final String base;
    private final Transport transport;
    private String session;

    Station(String host, String token) {
        this(host, token, url -> (HttpURLConnection) url.openConnection(Proxy.NO_PROXY));
    }
    Station(String host, String token, Transport transport) {
        if (!local(host)) throw new IllegalArgumentException("private IPv4 required");
        base = "http://" + host + ":18080";
        this.transport = transport;
        session = token;
    }

    private static boolean validToken(String token) {
        return token != null && token.matches("[a-zA-Z0-9_-]{32,160}");
    }

    String pair(String pin) throws IOException, JSONException {
        if (!pin.matches("[0-9]{8}")) throw new IllegalArgumentException("pin");
        request("/pair", new JSONObject().put("code",pin));
        return session;
    }

    Status status() throws IOException, JSONException {
        return Status.parse(request("/api/status",null));
    }

    void send(JSONObject payload) throws IOException, JSONException {
        if (!Boolean.TRUE.equals(request("/api/command",payload).opt("ok"))) throw new Failure(400);
    }

    private JSONObject request(String path, JSONObject body) throws IOException, JSONException {
        boolean pairing = path.equals("/pair");
        if (!pairing && !validToken(session)) throw new Failure(401);
        HttpURLConnection c = transport.connect(new URL(base+path));
        try {
            c.setInstanceFollowRedirects(false);
            c.setUseCaches(false);
            c.setConnectTimeout(3500);
            c.setReadTimeout(4500);
            c.setRequestProperty("Accept","application/json");
            c.setRequestProperty("Connection","close");
            if (!pairing) c.setRequestProperty("Cookie","standalone_auth="+session);
            if (body != null) {
                byte[] json = body.toString().getBytes(StandardCharsets.UTF_8);
                c.setRequestMethod("POST");
                c.setRequestProperty("Content-Type","application/json");
                c.setDoOutput(true);
                c.setFixedLengthStreamingMode(json.length);
                try (OutputStream out = c.getOutputStream()) { out.write(json); }
            }
            int code = c.getResponseCode();
            if (code != 200) throw new Failure(code);
            String candidate = null;
            if (pairing) {
                String cookie = c.getHeaderField("Set-Cookie");
                if (cookie == null || !cookie.startsWith("standalone_auth=")) throw new Failure(401);
                candidate = cookie.split(";",2)[0].substring("standalone_auth=".length());
                if (!validToken(candidate)) throw new Failure(401);
            }
            try (InputStream in = c.getInputStream(); ByteArrayOutputStream bytes = new ByteArrayOutputStream()) {
                byte[] block = new byte[4096];
                for (int count; (count = in.read(block)) != -1;) {
                    if (bytes.size() + count > 131072) throw new IOException("size");
                    bytes.write(block,0,count);
                }
                JSONObject result = new JSONObject(bytes.toString("UTF-8"));
                if (pairing) session = candidate;
                return result;
            }
        } finally { c.disconnect(); }
    }
}
