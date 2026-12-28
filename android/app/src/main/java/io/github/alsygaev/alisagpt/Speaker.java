package io.github.alsygaev.alisagpt;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.SweepGradient;
import android.view.View;

/** Illustration drawn at the density of the phone, without image assets. */
final class Speaker extends View {
    private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final boolean playing;
    Speaker(Context c, boolean playing) {
        super(c);
        this.playing=playing;
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
    }
    private void solid(int color) {
        p.setShader(null); p.setStyle(Paint.Style.FILL); p.setColor(color);
    }
    private void ellipse(Canvas canvas, float x, float y, float w, float h) {
        canvas.drawOval(x-w,y-h,x+w,y+h,p);
    }
    @Override protected void onDraw(Canvas c) {
        float s = Math.min(getWidth()/290f,getHeight()/158f);
        c.translate(getWidth()/2f, getHeight()/2f);
        c.scale(s,s);
        solid(Color.WHITE);
        p.setShader(new RadialGradient(0,-8,95,playing?0xffb7fff1:0xffd5c6ff,0x00ece9ff,Shader.TileMode.CLAMP));
        c.drawCircle(0,-8,95,p);
        p.setStrokeCap(Paint.Cap.ROUND);
        for (int i=0; i<10; i++) {
            float height = new float[]{6,10,19,32,14,9,23,11,6,3}[i];
            solid(Color.argb(230-18*i,playing?17:116,playing?165:79,playing?148:228));
            p.setStrokeWidth(3.2f);
            for (int side : new int[]{-1,1}) {
                float x = side*(65+i*7);
                c.drawLine(x,3-height*.65f,x,3+height*.65f,p);
            }
        }
        solid(0x157044be);
        for(int i=0;i<5;i++) ellipse(c,0,55,66-i*4,13-i);
        solid(0xff352e51);
        p.setShader(new LinearGradient(-54,0,54,0,new int[]{0xff241d38,0xff524a72,0xff342d50,0xff211c33},
                new float[]{0f,.26f,.75f,1f},Shader.TileMode.CLAMP));
        c.drawRoundRect(new RectF(-53,-38,53,48),12,12,p);
        ellipse(c,0,45,53,15);
        for (int row=0;row<20;row++) {
            for(int col=-13;col<=13;col++) {
                float x = col*3.65f + (row%2)*1.8f;
                float y = -25+row*3.65f + 9*(float)Math.sqrt(1-x*x/2809);
                solid(0x570b061c); c.drawCircle(x,y,1.18f,p);
                solid(0x30cec3ed); c.drawCircle(x,y+1,.63f,p);
            }
        }
        solid(0xff8274ac); ellipse(c,0,-36,53,17);
        solid(0xff392f54); ellipse(c,0,-39,52,16);
        solid(Color.WHITE);
        p.setShader(new SweepGradient(0,-39,playing?
                new int[]{0xff78f8ea,0xffd4fffc,0xff3bb3da,0xff78f8ea} :
                new int[]{0xff9f74ff,0xffff96e3,0xff9b76ff,0xff63daff,0xff9f74ff},null));
        ellipse(c,0,-39,49,14);
        solid(0xff241d3d); ellipse(c,0,-39,44,10.8f);
        solid(0xffe6defe);
        for (int i=-2; i<=2; i++) {
            float h = new float[]{1,3,5,2,1}[i+2];
            p.setStrokeWidth(1.7f); c.drawLine(i*3.6f,-39-h,i*3.6f,-39+h,p);
        }
        solid(playing?0xff6ce7ce:0xffd7c3ff); c.drawCircle(0,30,1.7f,p);
    }
}
