package io.github.alsygaev.alisagpt;

import org.json.JSONObject;

/** Explicitly offline. No saved station data or network transport. */
final class Demo {
    final Station.Status view = new Station.Status();

    Demo() {
        view.voice="cove"; view.led="rainbow"; view.phase="idle"; view.message="";
        view.loggedIn=true; view.agent=true; view.selected="1"; view.previous="2";
        view.chats.add(new Station.Chat("1","Идеи для путешествия",true));
        view.chats.add(new Station.Chat("2","План на выходные",true));
        view.chats.add(new Station.Chat("3","Новый рецепт",false));
    }
    void execute(JSONObject cmd) {
        String action=cmd.optString("action"), id=cmd.optString("chat_id");
        switch (action) {
            case "open": view.phase="active"; break;
            case "close": view.phase="idle"; break;
            case "new":
                if (view.chats.size() >= 64) return;
                id = String.valueOf(view.chats.size()+1);
                view.chats.add(new Station.Chat(id, "Чат "+id,true));
                select(id); break;
            case "previous": select(view.previous); break;
            case "select": select(id); break;
            case "rename":
                Station.Chat old=view.find(id);
                if (old!=null) view.chats.set(view.chats.indexOf(old),
                    new Station.Chat(id,cmd.optString("title"),old.confirmed));
                break;
            case "voice": view.voice=cmd.optString("voice"); break;
            case "led": view.led=cmd.optString("style"); break;
        }
    }
    private void select(String id) {
        if (view.find(id)==null) return;
        if (!id.equals(view.selected)) { view.previous=view.selected; view.selected=id; }
        view.phase="active";
    }
}
