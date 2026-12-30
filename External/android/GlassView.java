package io.deckglass.external;
import android.graphics.*;
import android.content.Context;
import android.widget.ImageView;
import android.graphics.drawable.BitmapDrawable;

public class GlassView extends ImageView {
 private final Paint paint=new Paint(Paint.FILTER_BITMAP_FLAG);
 private RuntimeShader shader;

 boolean enhance=true;
 int logged=0;
 public GlassView(Context c){
  super(c);
  try{
   shader=new RuntimeShader(
    "uniform shader src; uniform float2 scale; uniform float2 offset; uniform float2 size;"+
    "half3 tap(float2 p){return src.eval(clamp(p,float2(0.5),size-0.5)).rgb;}"+
    "half4 main(float2 pos){float2 uv=(pos-offset)/scale;"+
    "if(any(lessThan(uv,float2(0.0)))||any(greaterThan(uv,size)))return half4(0,0,0,1);"+
    "float2 b=floor(uv-0.5)+0.5;float2 t=uv-b;"+
    "float2 w0=t*(-0.5+t*(1.0-0.5*t));float2 w1=1.0+t*t*(-2.5+1.5*t);"+
    "float2 w2=t*(0.5+t*(2.0-1.5*t));float2 w3=t*t*(-0.5+0.5*t);"+
    "float2 w=w1+w2;float2 m=b+w2/w;float2 l=b-1.0;float2 r=b+2.0;"+
    "half3 cc=tap(m);half3 u=tap(float2(m.x,l.y));half3 d=tap(float2(m.x,r.y));"+
    "half3 leftC=tap(float2(l.x,m.y));half3 rightC=tap(float2(r.x,m.y));"+
    "float3 c=(tap(l)*w0.x+u*w.x+tap(float2(r.x,l.y))*w3.x)*w0.y+"+
    "(leftC*w0.x+cc*w.x+rightC*w3.x)*w.y+"+
    "(tap(float2(l.x,r.y))*w0.x+d*w.x+tap(r)*w3.x)*w3.y;"+
    "float3 diff=c-(u+d+leftC+rightC)*0.25;"+
    "c+=clamp(diff*0.18,float3(-0.037),float3(0.037));"+
    "return half4(clamp(c,0.0,1.0),1.0);}");
  }catch(Exception ex){android.util.Log.e("DeckGlass","GPU shader failed "+ex);}
 }
 @Override protected void onDraw(Canvas canvas){

  if(!enhance||shader==null||!canvas.isHardwareAccelerated()||!(getDrawable() instanceof BitmapDrawable)){super.onDraw(canvas);return;}
  Bitmap b=((BitmapDrawable)getDrawable()).getBitmap();
  int width=getWidth(),height=getHeight();
  float sx=width/(float)b.getWidth(),sy=height/(float)b.getHeight();
  float factor=getScaleType()==ScaleType.CENTER_CROP?Math.max(sx,sy):Math.min(sx,sy);
  BitmapShader source=new BitmapShader(b,Shader.TileMode.CLAMP,Shader.TileMode.CLAMP);
  source.setFilterMode(BitmapShader.FILTER_MODE_LINEAR);
  shader.setInputShader("src",source);
  shader.setFloatUniform("scale",factor,factor);
  shader.setFloatUniform("offset",(width-b.getWidth()*factor)/2,(height-b.getHeight()*factor)/2);
  shader.setFloatUniform("size",(float)b.getWidth(),(float)b.getHeight());
  paint.setShader(shader);
  canvas.drawRect(0,0,width,height,paint);
  if(logged!=height){logged=height;android.util.Log.i("DeckGlass","GPU cubic "+width+"x"+height);}
 }
}

