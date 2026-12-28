package io.github.alsygaev.alisagpt;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;

public final class ContractTest {
    private static int checks;
    private static void check(boolean ok) {
        checks++;
        if (!ok) throw new AssertionError("Check " + checks);
    }
    static final class Connection extends HttpURLConnection {
        final ByteArrayOutputStream posted=new ByteArrayOutputStream();
        int response=200;
        String reply="{}", cookie;
        Connection(URL url) { super(url); }
        @Override public int getResponseCode(){ return response; }
        @Override public InputStream getInputStream(){ return new ByteArrayInputStream(reply.getBytes(StandardCharsets.UTF_8)); }
        @Override public String getHeaderField(String name){ return "Set-Cookie".equals(name)?cookie:null; }
        @Override public OutputStream getOutputStream(){return posted;}
        @Override public void connect(){}
        @Override public boolean usingProxy(){return false;}
        @Override public void disconnect(){}
    }

    private static void fixtures() throws Exception {
        for (String good:new String[]{"127.0.0.1","10.0.2.2","172.16.0.1","172.31.255.9","192.168.1.13"}) check(Station.local(good));
        for (String bad:new String[]{"127.0.0.2","8.8.8.8","172.32.0.1","172.15.3.4","010.1.2.3",
                "192.168.0.256","10.0.0.2:18080","10.0.0.4@public","192.168.1.1/","hostname","::1"})
            check(!Station.local(bad));
        check(Station.titleValid("я".repeat(60)));
        for (String text:new String[]{"я".repeat(60)+"!","", "x\r", "a\tb", "a\nb"}) check(!Station.titleValid(text));
        String state="{\"phase\":\"active\",\"error\":\"sensitive marker\",\"settings\":{\"chats\":[]},"
                +"\"last_call\":{\"sent\":6,\"received\":\"seven\",\"microphone_bound\":true,\"private\":\"secret\"}}";
        Station.Status status=Station.Status.parse(new JSONObject(state));
        check(!status.message.contains("sensitive"));
        check(status.metrics.size()==2 && "6".equals(status.metrics.get("sent")));
        JSONObject limit=new JSONObject(state);
        JSONArray rows=limit.getJSONObject("settings").getJSONArray("chats");
        for (int n=0;n<64;n++) rows.put(new JSONObject().put("id",""+n).put("title","Чат"));
        check(Station.Status.parse(limit).chats.size()==64);
        rows.put(new JSONObject().put("id","extra").put("title","Чат"));
        try {Station.Status.parse(limit); throw new AssertionError();} catch (JSONException expected) {checks++;}
        List<Connection> calls=new ArrayList<>();
        String token="x".repeat(72);
        Station api=new Station("192.168.1.9",null,url->{
            Connection c=new Connection(url);
            c.cookie="standalone_auth="+token+"; HttpOnly; SameSite=Strict; Max-Age=2592000";
            if (url.getPath().equals("/api/status")) c.reply=state;
            if (url.getPath().equals("/api/command")) c.reply="{\"ok\":true}";
            calls.add(c);
            return c;
        });
        check(api.pair("00001234").equals(token));
        check(calls.get(0).posted.toString("UTF-8").equals("{\"code\":\"00001234\"}"));
        check(calls.get(0).getRequestProperty("Cookie")==null);
        check(api.status().inCall());
        check(calls.get(1).getRequestProperty("Cookie").equals("standalone_auth="+token));
        api.send(Station.command("rename","abc","Новое имя"));
        check(calls.get(2).posted.toString("UTF-8").contains("Новое имя"));
        for (Connection c:calls) check(!c.getInstanceFollowRedirects() && c.getURL().getPort()==18080);
        for (int code:new int[]{301,302,307,401,403,429,500}) {
            Station denied=new Station("10.2.3.4",null,url->{ Connection c=new Connection(url); c.response=code; return c; });
            try { denied.pair("00001111"); throw new AssertionError(); } catch(Station.Failure ex) {check(ex.code==code);}
        }
        try { Station.command("voice","bad","");throw new AssertionError(); }catch(IllegalArgumentException ex){checks++;}
        Demo demo=new Demo();
        demo.execute(Station.command("open","","")); check(demo.view.inCall());
        demo.execute(Station.command("new","","")); check("4".equals(demo.view.selected));
        demo.execute(Station.command("previous","","")); check("1".equals(demo.view.selected));
        demo.execute(Station.command("previous","","")); check("4".equals(demo.view.selected));
        demo.execute(Station.command("close","","")); check(!demo.view.inCall());
        System.out.println("Offline checks passed: "+checks);
    }
    private static Station.Status waitFor(Station api,String phase,String selected) throws Exception {
        for (int n=0;n<60;n++){
            Station.Status s=api.status();
            if (s.phase.equals(phase) && (selected==null || selected.equals(s.selected))) return s;
            Thread.sleep(50);
        }
        throw new AssertionError("Expected "+phase);
    }
    private static void integration(String auth) throws Exception {
        String code=new JSONObject(Files.readString(Paths.get(auth))).getString("code");
        Station api=new Station("127.0.0.1",null);
        api.pair(code);
        check(api.status().phase.equals("idle"));
        api.send(Station.command("open","",""));
        String first=waitFor(api,"active",null).selected;
        api.send(Station.command("rename",first,"Путешествие"));
        check(api.status().find(first).title.equals("Путешествие"));
        api.send(Station.command("new","",""));
        Station.Status current=api.status();
        for (int i=0;i<80 && (current.selected.equals(first)||!current.phase.equals("active"));i++){
            Thread.sleep(30); current=api.status();
        }
        String second=current.selected;
        check(!second.equals(first));
        api.send(Station.command("previous","","")); waitFor(api,"active",first);
        api.send(Station.command("select",second,"")); waitFor(api,"active",second);
        for (String v:Station.VOICES) {
            api.send(Station.command("voice",v,"")); check(api.status().voice.equals(v));
        }
        for (String l:Station.STYLES) {
            api.send(Station.command("led",l,"")); check(api.status().led.equals(l));
        }
        api.send(Station.command("close","","")); waitFor(api,"idle",second);
        System.out.println("Native panel pairing, chats, voices, lights and close passed");
    }
    public static void main(String[] args) throws Exception {
        fixtures();
        if (args.length==1) integration(args[0]);
    }
}
