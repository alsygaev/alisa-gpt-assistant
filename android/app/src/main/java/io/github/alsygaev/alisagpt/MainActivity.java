package io.github.alsygaev.alisagpt;

import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.InputFilter;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.KeyEvent;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MainActivity extends Ui {
    private static final String CODE_CMD="/data/opt/alisa-standalone/bin/alisa-standalone url";
    private static final String[] TABS={"Пульт","Чаты","Настройки"};
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Runnable tick = () -> refresh(null);
    private LinearLayout root, body;
    private ScrollView scroll;
    private Profiles profiles;
    private Station.Status view;
    private Demo demo;
    private Station api;
    private String host="", problem="";
    private int tab, generation;
    private boolean visible, loading, sending, connecting;
    private EditText address, pin;
    private TextView connect, warning;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        profiles = new Profiles(this);
        getWindow().setStatusBarColor(PAPER);
        getWindow().setNavigationBarColor(PAPER);
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        root=box(false); root.setBackgroundColor(PAPER);
        if (Build.VERSION.SDK_INT>=35) root.setOnApplyWindowInsetsListener((v,insets)->{
            v.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
            return insets;
        });
        setContentView(root);
        Object retained=getLastNonConfigurationInstance();
        if (retained instanceof Demo) {
            demo=(Demo)retained; view=demo.view;
            tab=saved==null?0:saved.getInt("tab"); render(false);
        } else if (saved!=null && saved.getBoolean("form")) {
            pairing(saved.getString("ip",""),"");
        } else startProfile(profiles.selected(),saved==null?0:saved.getInt("tab"));
    }

    @Override public Object onRetainNonConfigurationInstance() { return demo; }
    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putInt("tab",tab);
        state.putBoolean("form",address!=null);
        if (address!=null) state.putString("ip",address.getText().toString());
    }
    @Override protected void onStart() { super.onStart(); visible=true; schedule(100); }
    @Override protected void onStop() { visible=false; ui.removeCallbacks(tick); super.onStop(); }
    @Override protected void onDestroy() {
        generation++;
        ui.removeCallbacksAndMessages(null); io.shutdownNow(); super.onDestroy();
    }
    @Override public void onBackPressed() {
        if (address!=null && !profiles.selected().isEmpty()) startProfile(profiles.selected(),0);
        else if (tab!=0) navigate(0);
        else if (demo!=null) startProfile(profiles.selected(),0);
        else super.onBackPressed();
    }

    private void reset() {
        generation++; ui.removeCallbacks(tick);
        api=null; demo=null; view=null; address=null; pin=null; host=""; problem=""; tab=0;
        sending=false; loading=false; connecting=false;
    }
    private void page() {
        root.removeAllViews();
        scroll=add(root,new ScrollView(this),FILL,0,0,1);
        scroll.setVerticalScrollBarEnabled(false);
        body=box(false);
        int gutter=Math.max(dp(20),(getResources().getDisplayMetrics().widthPixels-dp(520))/2);
        body.setPadding(gutter,dp(14),gutter,dp(25));
        scroll.addView(body,new ScrollView.LayoutParams(FILL,WRAP));
    }
    private void toast(String msg) { Toast.makeText(this,msg,Toast.LENGTH_SHORT).show(); }
    private void hideKeyboard() {
        getSystemService(InputMethodManager.class).hideSoftInputFromWindow(root.getWindowToken(),0);
    }
    private void pairing(String ip,String alert) {
        reset(); page();
        LinearLayout row=add(body,box(true),0);
        TextView logo=add(row,label("Alisa GPT",23,INK,true),0,WRAP,0,1);
        logo.setTypeface(Typeface.DEFAULT_BOLD);
        if (!profiles.all().isEmpty()) add(row,button("Станции",MIST,PLUM,this::stations),WRAP,WRAP,0,0);
        else add(row,button("Помощь",MIST,PLUM,this::help),WRAP,WRAP,0,0);
        add(body,new Speaker(this,false),FILL,126,5,0);
        center(line(body,"Подключите Станцию",25,INK,true,4));
        center(line(body,"Телефон и колонка должны быть\nв одной доверенной сети Wi-Fi",15,GRAY,false,8));
        LinearLayout c=card(body,21);
        line(c,"IP-адрес Станции",14,INK,true,0);
        address=add(c,field("192.168.1.25", InputType.TYPE_CLASS_PHONE),8);
        address.setKeyListener(android.text.method.DigitsKeyListener.getInstance("0123456789."));
        address.setRawInputType(InputType.TYPE_CLASS_PHONE);
        address.setFilters(new InputFilter[]{new InputFilter.LengthFilter(15)});
        address.setContentDescription("IP-адрес Станции");
        address.setText(ip); address.setImeOptions(EditorInfo.IME_ACTION_NEXT);
        LinearLayout codes=add(c,box(true),13);
        add(codes,label("Код сопряжения",14,INK,true),0,WRAP,0,1);
        TextView how=label("Где взять код?",14,PLUM,true); pad(how,3,8);
        add(codes,tap(how,WHITE,6,this::help),WRAP,WRAP,0,0);
        pin=add(c,field("8 цифр",InputType.TYPE_CLASS_NUMBER|InputType.TYPE_NUMBER_VARIATION_PASSWORD),3);
        pin.setId(View.generateViewId());
        address.setNextFocusDownId(pin.getId());
        address.setNextFocusForwardId(pin.getId());
        address.setOnEditorActionListener((v,action,event)->{
            if (action==EditorInfo.IME_ACTION_NEXT || event!=null && event.getKeyCode()==KeyEvent.KEYCODE_ENTER) {
                pin.requestFocus();
                return true;
            }
            return false;
        });
        pin.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        pin.setFilters(new InputFilter[]{new InputFilter.LengthFilter(8)});
        pin.setContentDescription("Код сопряжения");
        pin.setImeOptions(EditorInfo.IME_ACTION_DONE);
        pin.setOnEditorActionListener((v,action,event)->{
            if (action==EditorInfo.IME_ACTION_DONE || event!=null && event.getKeyCode()==KeyEvent.KEYCODE_ENTER) {
                if (event==null || event.getAction()==KeyEvent.ACTION_DOWN) pair();
                return true;
            }
            return false;
        });
        warning=line(c,alert,14,RED,false,10);
        warning.setVisibility(alert.isEmpty()?View.GONE:View.VISIBLE);
        warning.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        connect=add(c,button("Подключить",VIOLET,WHITE,this::pair),16);
        add(body,button("Попробовать демо",Color.TRANSPARENT,PLUM,()->{
            hideKeyboard(); reset(); demo=new Demo(); view=demo.view; render(false);
        }),10);
        center(line(body,"Для подключения нужен запущенный режим Native. Панель работает по HTTP без шифрования.",13,GRAY,false,6));
    }

    private void help() {
        new AlertDialog.Builder(this).setTitle("Где взять код?")
                .setMessage("1. Установите Native на свою Станцию через мастер Windows или Linux и войдите в ChatGPT.\n\n"
                    +"2. Узнайте IP-адрес колонки в настройках роутера. В уже настроенном SSH-сеансе Станции выполните команду\n\n"
                    +CODE_CMD+"\n\n3. Введите восемь цифр из pairing_code. Не передавайте код другим людям.\n\n"
                    +"Порт 18080 должен быть доступен только в доверенной локальной сети.")
                .setPositiveButton("Понятно",null)
                .setNeutralButton("Копировать команду",(d,w)->{
                    getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("Команда Станции",CODE_CMD));
                    toast("Команда скопирована");
                }).show();
    }
    private void pair() {
        if (connecting) return;
        String ip=address.getText().toString().trim(), digits=pin.getText().toString();
        if (!Station.local(ip)) { address.setError("Нужен локальный IPv4-адрес"); address.requestFocus(); return; }
        if (!digits.matches("[0-9]{8}")) { pin.setError("Введите 8 цифр"); pin.requestFocus(); return; }
        hideKeyboard(); pin.setText(""); pairingBusy(true);
        int page=++generation;
        io.execute(()->{
            try {
                Station station=new Station(ip,null);
                String token=station.pair(digits);
                Station.Status status=station.status();
                String encrypted=Profiles.seal(ip,token);
                ui.post(()->{
                    if (generation!=page) return;
                    profiles.save(ip,encrypted);
                    reset(); host=ip; api=station; view=status;
                    render(false); schedule(3000);
                });
            } catch (Exception ex) {
                ui.post(()->{
                    if (generation!=page) return;
                    pairingBusy(false);
                    warning.setText(describe(ex,true));
                    warning.setVisibility(View.VISIBLE);
                });
            }
        });
    }
    private void pairingBusy(boolean busy) {
        connecting=busy;
        warning.setVisibility(View.GONE);
        enable(connect,!busy);
        address.setEnabled(!busy); pin.setEnabled(!busy);
        connect.setText(busy?"Подключение…":"Подключить");
    }
    private String describe(Exception ex,boolean pair) {
        if (ex instanceof Station.Failure) {
            int code=((Station.Failure)ex).code;
            if (code==401) return pair ? "Код не подошёл. Проверьте адрес и восемь цифр." : "Срок действия сессии истёк.";
            if (code==429) return "Слишком много попыток. Подождите минуту.";
            if (code==400) return "Станция отклонила команду. Обновите состояние.";
            return "Панель отклонила запрос. Проверьте адрес Станции.";
        }
        if (ex instanceof JSONException) return "Неизвестный ответ. Проверьте версию Native.";
        if (ex instanceof java.io.IOException) return "Нет связи. Проверьте Wi-Fi, адрес и запуск Native.";
        return "Не удалось сохранить доступ. Повторите сопряжение.";
    }
    private void startProfile(String ip,int toTab) {
        if (!Station.local(ip)) { pairing("",""); return; }
        reset(); host=ip; profiles.select(ip); tab=toTab; render(false);
        int page=generation;
        io.execute(()->{
            try {
                String token=profiles.restore(ip);
                if (token==null) throw new Station.Failure(401);
                ui.post(()->{
                    if (page!=generation) return;
                    api=new Station(ip,token); refresh(null);
                });
            } catch (Exception e) {
                ui.post(()->{ if (page==generation) expired(); });
            }
        });
    }
    private void expired() {
        String ip=host;
        profiles.expire(ip); profiles.select("");
        pairing(ip,"Подключите Станцию повторно.");
    }
    private void schedule(long delay) {
        ui.removeCallbacks(tick);
        if (api!=null && visible && !loading && !sending) ui.postDelayed(tick,delay);
    }
    private void refresh(JSONObject payload) {
        if (api==null || sending || (loading && payload==null)) return;
        if (!profiles.valid(host)) { expired(); return; }
        ui.removeCallbacks(tick);
        int page=++generation;
        loading=true; sending=payload!=null;
        Station station=api;
        io.execute(()->{
            try {
                if (payload!=null) station.send(payload);
                Station.Status status=station.status();
                ui.post(()->{
                    if (page!=generation) return;
                    boolean wasSending=sending;
                    boolean redraw=wasSending || !problem.isEmpty() || changed(status);
                    loading=false; sending=false; view=status; problem="";
                    if (redraw) render(true);
                    if (payload!=null && "voice".equals(payload.optString("action")) && !status.voice.equals(payload.optString("voice")))
                        toast("Станция не подтвердила смену голоса");
                    if (payload!=null && "led".equals(payload.optString("action")) && !status.led.equals(payload.optString("style")))
                        toast("Станция не подтвердила смену подсветки");
                    schedule(wasSending || status.phase.equals("connecting") || status.phase.equals("stopping") ? 650 : 3000);
                });
            } catch (Exception ex) {
                ui.post(()->{
                    if (page!=generation) return;
                    loading=false; sending=false;
                    if (ex instanceof Station.Failure && ((Station.Failure)ex).code==401) { expired(); return; }
                    problem=describe(ex,false); render(true);
                    schedule(6000);
                });
            }
        });
    }
    private boolean changed(Station.Status other) {
        if (view==null) return true;
        if (!view.phase.equals(other.phase) || !view.message.equals(other.message) || view.agent!=other.agent ||
                view.loggedIn!=other.loggedIn || !view.voice.equals(other.voice) || !view.led.equals(other.led) ||
                !view.selected.equals(other.selected) || !view.previous.equals(other.previous) ||
                view.chats.size()!=other.chats.size()) return true;
        for (int i=0;i<view.chats.size();i++) {
            Station.Chat a=view.chats.get(i), b=other.chats.get(i);
            if (!a.id.equals(b.id) || !a.title.equals(b.title) || a.confirmed!=b.confirmed) return true;
        }
        return false;
    }
    private void act(String action) { act(action,"",""); }
    private void act(String action,String arg,String title) {
        if (sending || view==null || !problem.isEmpty()) return;
        try {
            JSONObject data=Station.command(action,arg,title);
            if (demo!=null) { demo.execute(data); render(true); }
            else refresh(data);
        } catch (JSONException | IllegalArgumentException bad) { toast("Проверьте параметры команды"); }
    }
    private void navigate(int i) { tab=i; render(false); }
    private void render(boolean keepPosition) {
        int position=keepPosition ? scroll.getScrollY() : 0;
        page();
        LinearLayout row=add(body,box(true),0);
        LinearLayout who=add(row,box(false),0,WRAP,0,1);
        line(who,demo!=null?"ДЕМО  /  БЕЗ СЕТИ":"ALISA GPT",12,PLUM,true,0).setLetterSpacing(.08f);
        TextView name=line(who,demo==null?profiles.name(host):"Гостиная",23,INK,true,4);
        truncate(name);
        gap(row,6);
        add(row,button(demo!=null?"Выйти":"Станции",MIST,PLUM,()->{
            if (demo!=null) startProfile(profiles.selected(),0); else stations();
        }),WRAP,WRAP,0,0);
        if (!problem.isEmpty()) {
            LinearLayout warn=card(body,16); warn.setBackground(bg(ROSE,20));
            line(warn,problem,15,RED,true,0);
            line(warn,"Состояние разговора неизвестно.",14,RED,false,5);
            add(warn,button("Обновить",WHITE,RED,()->refresh(null)),12);
        }
        if (view==null) {
            if (problem.isEmpty()) center(line(body,"Подключение…",18,GRAY,false,70));
            else {
                add(body,button("Сопряжение заново",WHITE,PLUM,()->pairing(host,"")),12);
                add(body,button("Забыть Станцию",ROSE,RED,()->forget(host)),12);
            }
            return;
        }
        if (!view.message.isEmpty() && problem.isEmpty()) {
            TextView t=line(body,view.message,14,RED,false,12);
            pad(t,12,10); t.setBackground(bg(ROSE,14));
        }
        if (tab==0) dashboard();
        else if (tab==1) chats();
        else settings();
        LinearLayout nav=add(root,box(true),0);
        nav.setBackgroundColor(WHITE); pad(nav,10,9);
        for (int i=0;i<TABS.length;i++) {
            final int index=i;
            TextView b=button(TABS[i],i==tab?MIST:WHITE,i==tab?PLUM:GRAY,()->navigate(index));
            pad(b,2,8); b.setTextSize(15); b.setSelected(i==tab);
            add(nav,b,0,WRAP,0,1);
        }
        if (position>0) {
            ScrollView current=scroll;
            current.post(()->current.scrollTo(0,position));
        }
    }

    private void dashboard() {
        boolean online=problem.isEmpty();
        boolean playing=online && "active".equals(view.phase);
        boolean closing="stopping".equals(view.phase);
        String state="Алиса готова";
        if (!online) state="Нет связи";
        else if (playing) state="Чат открыт";
        else if (closing) state="Возвращаем Алису";
        else if (view.inCall()) state="Соединяемся…";
        else if (!view.loggedIn) state="Нужен вход в ChatGPT";
        else if (!view.agent) state="Агент недоступен";
        LinearLayout c=card(body,18);
        c.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{playing?MINT:0xffeae5ff,WHITE}));
        ((GradientDrawable)c.getBackground()).setCornerRadius(dp(26));
        TextView badge=label(demo!=null?"Демонстрация":online?"●   На связи":"●   Недоступна",13,
                online?GREEN:RED,true);
        pad(badge,12,6); badge.setBackground(bg(WHITE,20));
        c.setGravity(Gravity.CENTER_HORIZONTAL);
        add(c,badge,WRAP,WRAP,0,0);
        add(c,new Speaker(this,playing),FILL,146,4,0);
        center(line(c,state,24,INK,true,2));
        Station.Chat current=view.find(view.selected);
        TextView note=line(c,current==null?"Разговор на Станции":current.title,16,GRAY,false,6);
        truncate(note); center(note);
        boolean close=view.inCall();
        TextView open=add(c,button(close?"Закрыть чат":"Открыть чат",close?RED:VIOLET,WHITE,
                ()->act(close?"close":"open")),21);
        enable(open,online && !closing);
        LinearLayout buttons=add(body,box(true),12);
        TextView create=add(buttons,button("Новый чат",WHITE,PLUM,()->act("new")),0,WRAP,0,1);
        gap(buttons,10);
        TextView previous=add(buttons,button("Предыдущий",WHITE,PLUM,()->act("previous")),0,WRAP,0,1);
        enable(create,online && view.chats.size()<64 && !closing);
        enable(previous,online && view.find(view.previous)!=null && !closing);
        if (online && !view.loggedIn) line(body,"Первый вход в ChatGPT выполняется в мастере на компьютере.",14,RED,false,12);
        if (online && view.chats.size()>=64) line(body,"Все 64 чата заняты. Выберите существующий.",14,GRAY,false,12);
        String detail=demo!=null?"В демо звук не воспроизводится":playing?
                "Скажите «Алиса, закрой чат», чтобы завершить разговор":"Скажите «Алиса, открой чат»";
        center(line(body,detail,14,GRAY,false,21));
    }

    private void chats() {
        line(body,"Чаты",28,INK,true,24);
        line(body,view.chats.size()+" из 64  ·  Выбор открывает разговор",14,GRAY,false,4);
        TextView create=add(body,button("Новый чат",VIOLET,WHITE,()->{ navigate(0); act("new"); }),15);
        enable(create,problem.isEmpty() && view.chats.size()<64);
        if (view.chats.isEmpty()) line(body,"Здесь появятся чаты после первого разговора.",16,GRAY,false,24);
        for (Station.Chat chat:view.chats) {
            boolean current=chat.id.equals(view.selected);
            LinearLayout row=add(body,box(true),10);
            row.setBackground(bg(current?MIST:WHITE,18)); pad(row,6,5);
            LinearLayout left=add(row,box(false),0,WRAP,0,1); pad(left,10,10);
            line(left,chat.title,16,current?PLUM:INK,true,0);
            line(left,(current?"Выбран  ·  ":"")+(chat.confirmed?"Подтверждён":"Ожидает подтверждения"),13,GRAY,false,5);
            tap(left,Color.TRANSPARENT,14,()->{ navigate(0); act("select",chat.id,""); });
            left.setContentDescription("Открыть чат "+chat.title);
            TextView edit=button("•••",WHITE,PLUM,()->editTitle(chat));
            edit.setContentDescription("Переименовать "+chat.title);
            add(row,edit,50,WRAP,0,0);
            edit.setEnabled(problem.isEmpty()); left.setEnabled(problem.isEmpty());
        }
    }

    private void editTitle(Station.Chat chat) {
        String original=chat==null?profiles.name(host):chat.title;
        LinearLayout box=box(false); pad(box,20,12);
        EditText text=add(box,field("Название",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_CAP_SENTENCES),0);
        text.setText(original); text.selectAll();
        AlertDialog dlg=new AlertDialog.Builder(this).setTitle(chat==null?"Имя Станции":"Название чата")
                .setView(box).setNegativeButton("Отмена",null).setPositiveButton("Сохранить",null).show();
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
            String value=text.getText().toString().trim();
            if (!Station.titleValid(value)) { text.setError("От 1 до 120 байт UTF-8"); return; }
            if (chat==null) { profiles.rename(host,value); render(true); }
            else act("rename",chat.id,value);
            dlg.dismiss();
        });
        text.requestFocus();
    }
    private void settings() {
        line(body,"Настройки",28,INK,true,24);
        line(body,"Разговор",15,GRAY,true,18);
        entry(body,"Голос",voiceName(view.voice)+"  ·  Со следующего чата",()->choice(true));
        int pos=Arrays.asList(Station.STYLES).indexOf(view.led);
        entry(body,"Подсветка",(pos<0?"Неизвестно":Station.LIGHTS[pos])+"  ·  До перезапуска",()->choice(false));
        entry(body,"Диагностика","Вход, звук и состояние агента",this::diagnostics);
        if (demo==null) {
            line(body,"Устройство",15,GRAY,true,18);
            entry(body,"Имя Станции",profiles.name(host)+"  ·  "+host,()->editTitle(null));
            entry(body,"Как подключиться","Режим Native и код сопряжения",this::help);
            add(body,button("Забыть Станцию",ROSE,RED,()->forget(host)),14);
        } else add(body,button("Выйти из демо",VIOLET,WHITE,()->startProfile(profiles.selected(),0)),18);
        center(line(body,"Alisa GPT  ·  Android 1.0",13,GRAY,false,18));
    }
    private String voiceName(String voice) {
        return voice.isEmpty()?"Неизвестно":Character.toUpperCase(voice.charAt(0))+voice.substring(1);
    }
    private void choice(boolean voices) {
        if (!problem.isEmpty()) { toast("Проверьте связь со Станцией"); return; }
        String[] values=voices?Station.VOICES:Station.STYLES;
        String[] titles=voices?Station.VOICES.clone():Station.LIGHTS;
        if (voices) for (int i=0;i<titles.length;i++) titles[i]=voiceName(titles[i]);
        int selected=Arrays.asList(values).indexOf(voices?view.voice:view.led);
        new AlertDialog.Builder(this).setTitle(voices?"Голос ChatGPT":"Стиль подсветки")
            .setSingleChoiceItems(titles,selected,(d,w)->{
                d.dismiss(); act(voices?"voice":"led",values[w],"");
            }).setNegativeButton("Отмена",null).show();
    }
    private void diagnostics() {
        StringBuilder text=new StringBuilder(demo!=null?"Демонстрация":host+"  ·  Native");
        text.append("\nАгент Станции  ·  ").append(view.agent?"подключён":"нет связи");
        text.append("\nВход ChatGPT  ·  ").append(view.loggedIn?"сохранён":"требуется");
        text.append("\nФаза  ·  ").append(view.phase);
        if (!problem.isEmpty()) text.append("\nНет связи. Показаны последние данные.");
        if (!view.message.isEmpty()) text.append("\n").append(view.message);
        if (view.metrics.isEmpty()) text.append("\n\nСтатистики звонка пока нет.");
        for (Map.Entry<String,String> m : view.metrics.entrySet())
            text.append("\n").append(m.getKey()).append("  ·  ").append(m.getValue());
        new AlertDialog.Builder(this).setTitle("Диагностика").setMessage(text)
                .setPositiveButton("Готово",null).show();
    }
    private void forget(String ip) {
        new AlertDialog.Builder(this).setTitle("Забыть Станцию?")
                .setMessage("Профиль "+ip+" будет удалён с телефона. Разговоры и настройки колонки сохранятся.")
                .setNegativeButton("Отмена",null).setPositiveButton("Забыть",(d,w)->{
                    profiles.forget(ip); startProfile(profiles.selected(),0);
                }).show();
    }
    private void stations() {
        List<String> all=profiles.all(), items=new ArrayList<>();
        for (String ip:all) items.add(profiles.name(ip)+"  ·  "+ip);
        items.add("＋  Добавить Станцию");
        new AlertDialog.Builder(this).setTitle("Мои Станции")
            .setItems(items.toArray(new String[0]),(d,w)->{
                hideKeyboard();
                if (w==all.size()) pairing("","");
                else startProfile(all.get(w),0);
            }).setNegativeButton("Отмена",null).show();
    }
}
