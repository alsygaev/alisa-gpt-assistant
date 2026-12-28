package io.github.alsygaev.alisagpt;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class Profiles {
    private static final String KEY = "alisa.panel.session.v1";
    private final SharedPreferences data;
    Profiles(Context context) {
        data = context.getSharedPreferences("stations", Context.MODE_PRIVATE);
    }

    private static synchronized SecretKey key() throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        if (store.containsAlias(KEY)) return (SecretKey)store.getKey(KEY, null);
        KeyGenerator g = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        g.init(new KeyGenParameterSpec.Builder(KEY, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256).build());
        return g.generateKey();
    }
    private static String encode(byte[] bytes) { return Base64.encodeToString(bytes, Base64.NO_WRAP); }
    private static byte[] decode(String value) { return Base64.decode(value, Base64.NO_WRAP); }

    static String seal(String host, String token) throws Exception {
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.ENCRYPT_MODE,key());
        c.updateAAD(host.getBytes(StandardCharsets.US_ASCII));
        return encode(c.getIV())+"."+encode(c.doFinal(token.getBytes(StandardCharsets.US_ASCII)));
    }
    boolean valid(String host) {
        long age = System.currentTimeMillis() - data.getLong("time:"+host,0);
        return age>=0 && age<Station.TTL;
    }
    String restore(String host) throws Exception {
        if (!valid(host)) return null;
        String[] parts = data.getString("token:"+host,"").split("\\.");
        if (parts.length!=2) return null;
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.DECRYPT_MODE,key(),new GCMParameterSpec(128,decode(parts[0])));
        c.updateAAD(host.getBytes(StandardCharsets.US_ASCII));
        return new String(c.doFinal(decode(parts[1])), StandardCharsets.US_ASCII);
    }
    void save(String host,String encrypted) {
        data.edit().putString("name:"+host, name(host)).putString("token:"+host,encrypted)
                .putLong("time:"+host,System.currentTimeMillis()).putString("selected",host).apply();
    }
    String selected() { return data.getString("selected",""); }
    String name(String host) { return data.getString("name:"+host, "Моя Станция"); }
    void select(String host) { data.edit().putString("selected",host).apply(); }
    void rename(String host,String name) { data.edit().putString("name:"+host,name).apply(); }
    void forget(String host) {
        SharedPreferences.Editor edit = data.edit().remove("name:"+host).remove("token:"+host).remove("time:"+host);
        if (selected().equals(host)) edit.remove("selected");
        edit.apply();
    }
    void expire(String host) { data.edit().remove("token:"+host).remove("time:"+host).apply(); }
    List<String> all() {
        List<String> hosts = new ArrayList<>();
        for (String id : data.getAll().keySet())
            if (id.startsWith("name:") && Station.local(id.substring(5))) hosts.add(id.substring(5));
        Collections.sort(hosts);
        return hosts;
    }
}
