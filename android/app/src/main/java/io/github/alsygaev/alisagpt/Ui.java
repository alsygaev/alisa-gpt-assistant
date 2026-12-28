package io.github.alsygaev.alisagpt;

import android.app.Activity;
import android.content.res.ColorStateList;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;

class Ui extends Activity {
    static final int PAPER=0xFFF6F6FC, WHITE=0xFFFFFFFF, INK=0xff231f36, GRAY=0xff625d77,
            VIOLET=0xff6441db, MIST=0xffeeeaff, PLUM=0xff5132b6, GREEN=0xff117461,
            MINT=0xffdef7ef, RED=0xffad2949, ROSE=0xffffe7ee, LINE=0xffe6e3f0;
    static final int FILL=ViewGroup.LayoutParams.MATCH_PARENT, WRAP=ViewGroup.LayoutParams.WRAP_CONTENT;
    int dp(int size) { return Math.round(size*getResources().getDisplayMetrics().density); }
    void pad(View v,int h,int vert) { v.setPadding(dp(h),dp(vert),dp(h),dp(vert)); }
    LinearLayout box(boolean horizontal) {
        LinearLayout v = new LinearLayout(this);
        v.setOrientation(horizontal ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        if (horizontal) v.setGravity(Gravity.CENTER_VERTICAL);
        return v;
    }
    <T extends View> T add(LinearLayout parent,T v,int width,int height,int top,float weight) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(width>0?dp(width):width,
                height>0?dp(height):height,weight);
        lp.topMargin=dp(top);
        parent.addView(v,lp);
        return v;
    }
    <T extends View> T add(LinearLayout parent,T v,int top) { return add(parent,v,FILL,WRAP,top,0); }
    void gap(LinearLayout row,int w) { add(row,new View(this),w,1,0,0); }
    GradientDrawable bg(int color,int radius) {
        GradientDrawable d = new GradientDrawable();
        d.setCornerRadius(dp(radius)); d.setColor(color);
        return d;
    }
    TextView label(String value,int sp,int color,boolean bold) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP,sp);
        t.setTextColor(color);
        t.setTypeface(Typeface.create("sans-serif"+(bold?"-medium":""),Typeface.NORMAL));
        t.setIncludeFontPadding(false);
        t.setLineSpacing(dp(2),1);
        return t;
    }
    TextView line(LinearLayout parent,String text,int sp,int color,boolean bold,int top) {
        return add(parent,label(text,sp,color,bold),top);
    }
    void center(TextView v) { v.setGravity(Gravity.CENTER); }
    void truncate(TextView t) { t.setSingleLine(true); t.setEllipsize(TextUtils.TruncateAt.END); }
    <T extends View> T tap(T v,int color,int radius,Runnable handler) {
        v.setBackground(new RippleDrawable(ColorStateList.valueOf(0x277558d3),bg(color,radius),null));
        v.setOnClickListener(clicked -> handler.run());
        v.setFocusable(true);
        return v;
    }
    TextView button(String title,int bgColor,int fgColor,Runnable action) {
        TextView t = label(title,16,fgColor,true);
        t.setMinHeight(dp(50)); pad(t,12,10); center(t);
        t.setAccessibilityDelegate(new View.AccessibilityDelegate() {
            @Override public void onInitializeAccessibilityNodeInfo(View host,android.view.accessibility.AccessibilityNodeInfo node) {
                super.onInitializeAccessibilityNodeInfo(host,node);
                node.setClassName("android.widget.Button");
            }
        });
        return tap(t,bgColor,16,action);
    }
    void enable(TextView b, boolean yes) { b.setEnabled(yes); b.setAlpha(yes?1:.45f); }
    LinearLayout card(LinearLayout parent,int top) {
        LinearLayout v = add(parent,box(false),top);
        v.setBackground(bg(WHITE,24)); pad(v,18,18);
        return v;
    }
    EditText field(String hint,int type) {
        EditText e = new EditText(this);
        e.setSingleLine(true); e.setInputType(type); e.setTextSize(17);
        e.setTextColor(INK); e.setHintTextColor(0xff807b95); e.setHint(hint);
        e.setTypeface(Typeface.DEFAULT);
        e.setMinHeight(dp(52)); pad(e,14,10);
        e.setSaveEnabled(false);
        GradientDrawable d=bg(PAPER,13); d.setStroke(dp(1),LINE); e.setBackground(d);
        e.setOnFocusChangeListener((v,focus)->d.setStroke(dp(1),focus?VIOLET:LINE));
        return e;
    }
    LinearLayout entry(LinearLayout parent,String title,String detail,Runnable action) {
        LinearLayout r=add(parent,box(true),8);
        pad(r,16,14);
        LinearLayout texts=add(r,box(false),0,WRAP,0,1);
        line(texts,title,16,INK,true,0);
        if (!detail.isEmpty()) line(texts,detail,14,GRAY,false,4);
        if (action!=null) {
            gap(r,8); add(r,label("›",24,PLUM,false),WRAP,WRAP,0,0);
            tap(r,WHITE,17,action);
        } else r.setBackground(bg(WHITE,17));
        return r;
    }
}
