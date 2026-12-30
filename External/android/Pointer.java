package io.deckglass.external;
import android.graphics.*;
import android.view.*;
import android.widget.ImageView;
import android.content.Context;
import java.net.*;
import java.io.*;
class Pointer extends View {
 GlassView screen;
 Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
 Path arrow=new Path();
 volatile int session;
 boolean enabled=true;
 int x,y,w,h;
 boolean visible,received; Bitmap icon;float hotX,hotY,scale;
 Pointer(Context context,GlassView g){
  super(context);screen=g;
  arrow.moveTo(0,0);arrow.lineTo(3,46);arrow.lineTo(14,35);arrow.lineTo(24,55);arrow.lineTo(33,50);arrow.lineTo(23,31);arrow.lineTo(41,31);arrow.close();
  p.setStrokeJoin(Paint.Join.ROUND);
 }
 public void stop(){session++;visible=false;received=false;icon=null;invalidate();}
 public void open(String config){
  stop();if(!config.matches("[0-9]{1,5}_[0-9a-f]{32}"))return;
  int id=session;
  new Thread(()->{
   String[] t=config.split("_");boolean logged=false;
   while(session==id){
    try(Socket s=new Socket("127.0.0.1",Integer.parseInt(t[0]))){
     s.setSoTimeout(2500);s.getOutputStream().write(t[1].getBytes("US-ASCII"));
     BufferedReader r=new BufferedReader(new InputStreamReader(s.getInputStream()));
     String last="";
     while(session==id){
      String msg=r.readLine();if(msg==null)break;if(msg.startsWith("ICON ")){
       last="";String[] parts=msg.split(" ",6);
       int iw=Integer.parseInt(parts[1]),ih=Integer.parseInt(parts[2]),hx=Integer.parseInt(parts[3]),hy=Integer.parseInt(parts[4]);
       if(iw<1||ih<1||iw>256||ih>256){post(()->{if(session==id){received=true;icon=null;invalidate();}});continue;}
       byte[] bytes=android.util.Base64.decode(parts[5],0);if(bytes.length!=iw*ih*4)break;
       int[] pixels=new int[iw*ih];int left=iw,right=-1,top=ih,bottom=-1;
       for(int i=0;i<pixels.length;i++){
        int k=i*4,alpha=bytes[k]&255;if(alpha==0)continue;
        pixels[i]=Color.argb(alpha,Math.min(255,(bytes[k+1]&255)*255/alpha),Math.min(255,(bytes[k+2]&255)*255/alpha),Math.min(255,(bytes[k+3]&255)*255/alpha));
        if(alpha>12){left=Math.min(left,i%iw);right=Math.max(right,i%iw);top=Math.min(top,i/iw);bottom=Math.max(bottom,i/iw);}
       }
       int extent=Math.max(right-left+1,bottom-top+1);
       Bitmap result=extent>0?Bitmap.createBitmap(pixels,iw,ih,Bitmap.Config.ARGB_8888):null;
       if(extent>0)android.util.Log.i("DeckGlass","Cursor "+iw+"x"+ih+" hot "+hx+","+hy+" -> 28px");
       post(()->{if(session==id){received=true;icon=result;hotX=hx;hotY=hy;scale=28f/Math.max(1,extent);invalidate();}});
       continue;
      }
      if(msg.equals(last))continue;last=msg;
      String[] xy=msg.split(" ");if(xy.length!=5)break;
      int px=Integer.parseInt(xy[0]),py=Integer.parseInt(xy[1]),sw=Integer.parseInt(xy[2]),sh=Integer.parseInt(xy[3]);
      if(!logged){android.util.Log.i("DeckGlass","Pointer "+sw+"x"+sh);logged=true;}
      post(()->{if(session==id){x=px;y=py;w=sw;h=sh;visible=xy[4].equals("1");invalidate();}});
     }
    }catch(Exception ignored){}
    if(session==id){post(()->{if(session==id){visible=false;invalidate();}});android.os.SystemClock.sleep(1500);}
   }
  }).start();
 }
 protected void onDraw(Canvas c){
  if(!enabled||!visible||w<=0||h<=0||screen.getDrawable()==null)return;
  float fw=screen.getDrawable().getIntrinsicWidth(),fh=screen.getDrawable().getIntrinsicHeight();
  if(fw>1920)return;
  float zoom=Math.min(fw/w,fh/h);
  float[] pt={(fw-w*zoom)/2+x*zoom,(fh-h*zoom)/2+y*zoom};
  screen.getImageMatrix().mapPoints(pt);
  c.save();c.translate(pt[0],pt[1]);if(received){
   if(icon!=null){c.scale(scale,scale);p.setFilterBitmap(true);c.drawBitmap(icon,-hotX,-hotY,p);}
   c.restore();return;
  }
  c.scale(.5f,.5f);p.setColor(Color.BLACK);p.setStrokeWidth(6);p.setStyle(Paint.Style.STROKE);c.drawPath(arrow,p);p.setStyle(Paint.Style.FILL);p.setColor(Color.WHITE);c.drawPath(arrow,p);c.restore();
 }
}
