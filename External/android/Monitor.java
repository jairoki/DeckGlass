package io.deckglass.external;
import android.app.*;
import android.content.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import android.graphics.*;
import java.io.*;
import java.net.*;
import java.util.concurrent.atomic.*;
public class Monitor extends Activity {
 volatile boolean dark=true,touch=false,sound=true;
 volatile int link=0,audioId=0;
 volatile long lastVideo;
 final java.util.concurrent.LinkedBlockingQueue<String> events=new java.util.concurrent.LinkedBlockingQueue<>(128);
 boolean pressed=false;
 boolean gameExternal; boolean game; Button steam; Button darkBtn,touchBtn,soundBtn;
 void paint(){
  darkBtn.setText(dark?"두 화면으로":"갤탭만 보기");
  touchBtn.setText(touch?"터치 켬":"터치 끔");
  soundBtn.setText(sound?"갤탭 소리":"덱 소리");
  for(Button b:new Button[]{darkBtn,touchBtn,soundBtn})b.setTextColor(0xff89ebd6);
  show();
 }
 void sendEvent(String e){if(!events.offer(e)){events.clear();events.offer("U 0 0");pressed=false;}}
 boolean gesture(View v,MotionEvent e){
  if(!touch)return false;
  int a=e.getActionMasked();
  if(e.getPointerCount()>1||a==MotionEvent.ACTION_CANCEL||a==MotionEvent.ACTION_UP){
   if(pressed)sendEvent("U 0 0");
   pressed=false;
   if(a==MotionEvent.ACTION_POINTER_DOWN)show();
   return true;
  }
  if(image.getDrawable()==null)return true;
  Matrix inverse=new Matrix(); image.getImageMatrix().invert(inverse);
  float[] xy={e.getX(),e.getY()};inverse.mapPoints(xy);
  float x=xy[0]/image.getDrawable().getIntrinsicWidth(),y=xy[1]/image.getDrawable().getIntrinsicHeight();
  if(a==MotionEvent.ACTION_DOWN){
   if(x<0||y<0||x>1||y>1)return true;
   pressed=true;hide.run();
  }
  if(pressed)sendEvent((a==MotionEvent.ACTION_DOWN?"D ":"M ")+Math.round(Math.max(0,Math.min(1,x))*32767)+" "+Math.round(Math.max(0,Math.min(1,y))*32767));
  return true;
 }
 void audio(String url,int id,int channel){
  android.media.AudioTrack track=null;
  HttpURLConnection c=null;
  try{
   android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_AUDIO);
   int size=android.media.AudioTrack.getMinBufferSize(48000,12,2);
   track=new android.media.AudioTrack.Builder().setAudioAttributes(new android.media.AudioAttributes.Builder().setUsage(1).setContentType(2).build()).setAudioFormat(new android.media.AudioFormat.Builder().setSampleRate(48000).setChannelMask(12).setEncoding(2).build()).setBufferSizeInBytes(Math.max(size,7680)).setPerformanceMode(1).build();
   c=(HttpURLConnection)new URL(url+"pcm").openConnection(Proxy.NO_PROXY);c.setInstanceFollowRedirects(false);c.setConnectTimeout(2000);c.setReadTimeout(3000);
   DataInputStream in=new DataInputStream(c.getInputStream());track.play(); byte[] buf=new byte[960];int count=0;
   while(link==id&&audioId==channel&&sound){
    in.readFully(buf);
    if(track.write(buf,0,buf.length)!=buf.length)throw new IOException();
    if(++count==200)android.util.Log.i("DeckGlass","Stereo PCM played "+track.getPlaybackHeadPosition());
   }
  }catch(Exception ex){android.util.Log.w("DeckGlass","audio "+ex);}
  finally{
   if(track!=null)track.release();if(c!=null)c.disconnect();
   if(link==id&&audioId==channel&&sound)runOnUiThread(()->{if(link==id&&audioId==channel){sound=false;paint();Toast.makeText(this,"오디오 연결이 끊겨 덱 소리로 돌아갈게",0).show();}});
  }
 }
 void startLink(){
  if(base.isEmpty()){link++;return;}
  sound=prefs.getBoolean("sound",true);paint();int id=++link;audioId++;events.clear();pressed=false;lastVideo=0;
  String url=base;
  new Thread(()->{
   try{
    while(id==link&&lastVideo==0)Thread.sleep(100);
    if(id!=link)return;
    URL u=new URL(url);
    try(Socket socket=new Socket("127.0.0.1",u.getPort())){
     socket.setTcpNoDelay(true);socket.setSoTimeout(4000);
     PrintWriter out=new PrintWriter(socket.getOutputStream(),true);
     BufferedReader reply=new BufferedReader(new InputStreamReader(socket.getInputStream()));
     out.print("GET "+u.getPath()+"control HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n");out.flush();
     String prev="";long next=0;boolean playing=false;
     while(id==link&&SystemClock.elapsedRealtime()-lastVideo<5200){
      String state="S "+(dark?1:0)+" "+(touch?1:0)+" "+(sound?1:0);
      if(!prev.equals(state)||SystemClock.elapsedRealtime()>next){
       out.println(state);
       if(!"OK".equals(reply.readLine()))throw new IOException();
       if(id!=link)return;
       if(state.endsWith("1")&&!playing){
        playing=true;int channel=++audioId;new Thread(()->audio(url,id,channel)).start();
       }else if(state.endsWith("0")&&playing){playing=false;audioId++;}
       next=SystemClock.elapsedRealtime()+700;prev=state;
       android.util.Log.d("DeckGlass","controls "+state);
      }
      String event=events.poll(80,java.util.concurrent.TimeUnit.MILLISECONDS);
      if(event!=null)out.println(event);
     }
    }
   }catch(Exception ex){android.util.Log.w("DeckGlass","control "+ex);}
   if(id==link)runOnUiThread(()->{if(id==link){audioId++;dark=false;touch=false;sound=false;paint();Toast.makeText(this,"제어 연결 종료 · 다시 연결을 눌러 줘",0).show();}});
  }).start();
 }

 GlassView image; Pointer pointer;
 TextView status;
 LinearLayout panel,buttons;
 String base="";
 volatile int generation;
 Button[] choices=new Button[3];
 String[] labels={"압축 강함","압축 보통","압축 약함"};
 Button modeButton,landingMode;
 String nextMode="speed";
 final String[] modeKeys={"speed","quality","sharp","ultra"};
 final String[] names={"1  고프레임","2  균형","3  선명","4  초고화질"};
 final String[] modes=names.clone();
 int selectedMode(){return Math.max(0,java.util.Arrays.asList(modeKeys).indexOf(nextMode));}
 void modeLabel(){
  String label="게임 모드 설정  ·  "+modes[selectedMode()];
  for(Button b:new Button[]{modeButton,landingMode})if(b!=null)b.setText(label);
 }
 void chooseMode(){
  String url=switchUrl.isEmpty()?base:switchUrl;
  if(url.isEmpty()){Toast.makeText(this,"스팀덱을 USB로 연결한 뒤 선택해 줘",1).show();return;}
  String[] options=modes;
  new AlertDialog.Builder(this).setTitle("게임 모드 화질 · 연결 기기 기준").setSingleChoiceItems(options,selectedMode(),(dialog,i)->{
   dialog.dismiss();String value=modeKeys[i];
   new Thread(()->{
    HttpURLConnection c=null;
    try{
     c=(HttpURLConnection)new URL(url+"profile/"+value).openConnection(Proxy.NO_PROXY);
     c.setConnectTimeout(2500);c.setReadTimeout(9500);c.setRequestMethod("POST");c.setInstanceFollowRedirects(false);
     int status=c.getResponseCode();if(status!=200&&status!=204)throw new IOException();
     runOnUiThread(()->{nextMode=value;prefs.edit().putString("preset",value).apply();modeLabel();show();
      Toast.makeText(this,status==200?"송출 해상도 변경 완료":"저장 완료 · 다음 게임 모드 진입 시 적용",1).show();});
    }catch(Exception e){runOnUiThread(()->Toast.makeText(this,"변경 실패 · 수신 해상도와 USB 연결을 확인해 줘",1).show());}
    finally{if(c!=null)c.disconnect();}
   }).start();
  }).setNegativeButton("취소",null).show();
 }
 SharedPreferences prefs;
 Handler ui=new Handler(Looper.getMainLooper());
 Runnable hide=()->panel.setVisibility(View.GONE);
 int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
 Button button(String text,Runnable action){
  Button b=new Button(this); b.setText(text); b.setTextColor(0xffffffff); b.setBackgroundColor(0xff24344b);
  b.setMinWidth(dp(66));b.setMinimumWidth(dp(66));b.setTextSize(13);b.setOnClickListener(v->action.run()); LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-2,dp(48)); p.leftMargin=dp(8); buttons.addView(b,p);return b;
 }
 void show(){ui.removeCallbacks(hide);panel.setVisibility(View.VISIBLE);ui.postDelayed(hide,6500);}
 void select(int q){
  prefs.edit().putInt("quality6",q).apply();
  for(int i=0;i<3;i++){choices[i].setBackgroundColor(i==q?0xff80efd2:0xff24344b);choices[i].setTextColor(i==q?0xff102135:0xffffffff);}
  show();
 }
 public void onCreate(Bundle saved){
  super.onCreate(saved);getWindow().setDecorFitsSystemWindows(false);
  Display display=getWindowManager().getDefaultDisplay();
  Display.Mode best=display.getMode();
  for(Display.Mode m:display.getSupportedModes())if(m.getPhysicalWidth()==best.getPhysicalWidth()&&m.getPhysicalHeight()==best.getPhysicalHeight()&&m.getRefreshRate()>best.getRefreshRate())best=m;
  WindowManager.LayoutParams w=getWindow().getAttributes();w.preferredDisplayModeId=best.getModeId();w.preferredRefreshRate=best.getRefreshRate();getWindow().setAttributes(w);
  android.util.Log.i("DeckGlass","Requested Hz "+best.getRefreshRate());
  prefs=getPreferences(0);
  getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
  FrameLayout root=new FrameLayout(this);root.setBackgroundColor(Color.BLACK);
  image=new GlassView(this);image.setScaleType(prefs.getBoolean("fill6",false)?ImageView.ScaleType.CENTER_CROP:ImageView.ScaleType.FIT_CENTER);root.addView(image,-1,-1);pointer=new Pointer(this,image);root.addView(pointer,-1,-1);
  panel=new LinearLayout(this);panel.setGravity(Gravity.CENTER_VERTICAL);panel.setPadding(dp(22),dp(14),dp(22),dp(14));panel.setBackgroundColor(0xf00c192c);
  status=new TextView(this);status.setTextColor(0xff91f0d8);status.setTextSize(15);panel.addView(status,new LinearLayout.LayoutParams(0,-2,1));
  buttons=panel;
  steam=button("Steam 열기",()->{if(game){
   new AlertDialog.Builder(this).setTitle("외부 모니터로 전환할까?").setMessage("게임 모드와 실행 중인 게임이 종료돼. 먼저 저장해 줘.").setNegativeButton("취소",null).setPositiveButton("전환",(d,which)->sendEvent("DESKTOP")).show();return;}dark=true;paint();ui.postDelayed(()->sendEvent("BIGPICTURE"),800);});
  soundBtn=button("",()->{sound=!sound;prefs.edit().putBoolean("sound",sound).apply();paint();});
  touchBtn=button("",()->{touch=!touch;paint();if(touch)Toast.makeText(this,"두 손가락으로 화면을 누르면 메뉴가 열려",0).show();});
  darkBtn=button("",()->{dark=!dark;paint();});
  paint();image.setOnTouchListener(this::gesture);
  LinearLayout group=new LinearLayout(this);group.setOrientation(LinearLayout.VERTICAL);group.setBackgroundColor(0xf00c192c);
  group.addView(panel); buttons=new LinearLayout(this);buttons.setGravity(Gravity.CENTER);buttons.setPadding(0,0,0,dp(12));group.addView(buttons);panel=group;
  for(int i=0;i<3;i++){int q=i;choices[i]=button(labels[i],()->{select(q);connect();});}
  image.enhance=prefs.getBoolean("gpu",true);
  Button gpu=button("",()->{});gpu.setText(image.enhance?"GPU 선명":"기본 확대");
  gpu.setOnClickListener(v->{image.enhance=!image.enhance;prefs.edit().putBoolean("gpu",image.enhance).apply();gpu.setText(image.enhance?"GPU 선명":"기본 확대");image.invalidate();show();});
  Button sleep=button("덱 절전",()->Toast.makeText(this,"길게 누르면 스팀덱을 절전 모드로 전환해",0).show());
  sleep.setOnLongClickListener(v->{new AlertDialog.Builder(this).setTitle("스팀덱을 절전 모드로 전환할까?").setMessage("화면과 소리 전송이 멈춰. 다시 켤 때는 스팀덱 전원 버튼을 눌러 줘.").setNegativeButton("취소",null).setPositiveButton("절전",(d,which)->sendEvent("SUSPEND")).show();return true;});
  Button fit=button("",()->{});fit.setText(prefs.getBoolean("fill6",false)?"원본 맞춤":"화면 채움");fit.setOnClickListener(v->{boolean f=!prefs.getBoolean("fill6",false);prefs.edit().putBoolean("fill6",f).apply();image.setScaleType(f?ImageView.ScaleType.CENTER_CROP:ImageView.ScaleType.FIT_CENTER);fit.setText(f?"원본 맞춤":"화면 채움");show();});button("다시 연결",()->{connect();startLink();});
  modeButton=new Button(this);modeButton.setTextColor(0xff91f0d8);modeButton.setBackgroundColor(0xff162841);
  modeButton.setOnClickListener(v->chooseMode());group.addView(modeButton,new LinearLayout.LayoutParams(-1,dp(48)));
  FrameLayout.LayoutParams pos=new FrameLayout.LayoutParams(-1,-2,Gravity.BOTTOM);root.addView(panel,pos);
  image.setOnClickListener(v->{if(panel.isShown())hide.run();else show();});WindowManager.LayoutParams screen=getWindow().getAttributes();screen.layoutInDisplayCutoutMode=3;getWindow().setAttributes(screen);setContentView(root);
  landing(root);
  select(prefs.getInt("quality6",1)); read(getIntent());
 }
 LinearLayout welcome;
 TextView detail;
 Button start,mirror;
 String switchUrl="";
 void landing(FrameLayout root){
  welcome=new LinearLayout(this);welcome.setGravity(Gravity.CENTER);welcome.setOrientation(LinearLayout.VERTICAL);welcome.setBackgroundColor(0xff091525);
  TextView mark=new TextView(this);mark.setText("DECKGLASS   /   USB");mark.setLetterSpacing(.18f);mark.setTextSize(16);mark.setTextColor(0xff80efd2);welcome.addView(mark);
  TextView title=new TextView(this);title.setText("갤탭 외부 모니터");title.setTextSize(36);title.setTypeface(Typeface.DEFAULT_BOLD);title.setTextColor(Color.WHITE);title.setPadding(0,dp(16),0,dp(14));welcome.addView(title);
  detail=new TextView(this);detail.setTextSize(17);detail.setGravity(Gravity.CENTER);detail.setTextColor(0xffc4d3e8);detail.setPadding(0,0,0,dp(26));welcome.addView(detail);
  start=new Button(this);start.setBackgroundColor(0xff80efd2);start.setTextColor(0xff092326);start.setTextSize(16);
  start.setOnClickListener(v->{
   if(switchUrl.isEmpty()){connect();startLink();return;}
   new AlertDialog.Builder(this).setTitle("외부 모니터로 전환할까?").setMessage("게임 모드가 종료되고 KDE 데스크톱에서 가상 화면을 열어. 진행 중인 게임을 먼저 저장해 줘.").setNegativeButton("취소",null).setPositiveButton("전환",(dlg,which)->requestMode(false)).show();
  });
  welcome.addView(start,new LinearLayout.LayoutParams(dp(256),dp(52)));mirror=new Button(this);mirror.setText("게임 모드 화면 복제");
  mirror.setOnClickListener(v->requestMode(true));welcome.addView(mirror,new LinearLayout.LayoutParams(dp(256),dp(52)));landingMode=new Button(this);landingMode.setOnClickListener(v->chooseMode());welcome.addView(landingMode,new LinearLayout.LayoutParams(dp(370),dp(52)));root.addView(welcome,-1,-1);
 }
 void waiting(){
  welcome.setVisibility(View.VISIBLE);start.setEnabled(true);mirror.setEnabled(true);mirror.setVisibility(!switchUrl.isEmpty() && prefs.getBoolean("gameGate",false)?View.VISIBLE:View.GONE);
  start.setText(switchUrl.isEmpty()?"연결 다시 확인":"KDE 가상 모니터 시작");
  detail.setText(switchUrl.isEmpty()?"등록한 스팀덱을 USB로 연결해 줘.\n독립 화면이 준비되면 자동으로 열려.":"USB를 연결한 채 게임 모드에 다시 들어가면 외부 출력을 시도해.\n게임 모드 화면 복제 시 내장 화면도 켜져 있어.");
 }
 void requestMode(boolean copy){
  final String url=switchUrl;start.setEnabled(false);mirror.setEnabled(false);detail.setText("화면 준비 중…");
  new Thread(()->{try{
   HttpURLConnection c=(HttpURLConnection)new URL(copy?url+"mirror":url).openConnection(Proxy.NO_PROXY);
   c.setInstanceFollowRedirects(false);c.setConnectTimeout(3500);c.setReadTimeout(5000);c.setRequestMethod("POST");
   int code=c.getResponseCode();c.disconnect();if(code!=204)throw new IOException();
   runOnUiThread(()->{if(switchUrl.equals(url))detail.setText(copy?"게임 모드 화면 복제 중…":"가상 화면을 준비하고 있어…\n공유 창이 나타나면 가상 화면을 선택해 줘.");});
  }catch(Exception ex){runOnUiThread(()->{if(switchUrl.equals(url)){waiting();detail.setText("연결을 확인한 뒤 다시 시도해 줘.");}});}}).start();
 }
 void read(Intent i){
  String sizes=i.getStringExtra("sizes");
  if(sizes!=null&&sizes.matches("[0-9]{2,4}x[0-9]{2,4}(_[0-9]{2,4}x[0-9]{2,4}){3}")){
   String[] dims=sizes.split("_");
   for(int n=0;n<4;n++)modes[n]=names[n]+"  ·  "+dims[n].replace("x"," × ");
  }
  String picked=i.getStringExtra("preset");
  if(java.util.Arrays.asList(modeKeys).contains(picked))prefs.edit().putString("preset",picked).apply();
  nextMode=prefs.getString("preset","speed");modeLabel();
  String gate=i.getStringExtra("gate");
  if(gate!=null&&gate.matches("http://127[.]0[.]0[.]1:[0-9]{1,5}/[a-zA-Z0-9_-]{28,40}/")){
   prefs.edit().putBoolean("gameGate","game".equals(i.getStringExtra("mode"))).putString("gate",gate).remove("base").apply();
  }
  String ptr=i.getStringExtra("pointer");
  if(ptr!=null&&ptr.matches("[0-9]{1,5}_[0-9a-f]{32}"))prefs.edit().putString("pointer",ptr).apply();
  String s=i.getStringExtra("stream");
  if(s!=null && s.matches("http://127[.]0[.]0[.]1:[0-9]{1,5}/[a-zA-Z0-9_-]{28,40}/"))prefs.edit().putString("base",s).remove("gate").apply();
  switchUrl=prefs.getString("gate","");
  base=prefs.getString("base","");
  if(s!=null && s.equals(base))prefs.edit().putBoolean("gameExternal","gameExternal".equals(i.getStringExtra("mode"))).putBoolean("game","game".equals(i.getStringExtra("mode"))).apply();
  gameExternal=prefs.getBoolean("gameExternal",false);game=gameExternal||prefs.getBoolean("game",false);
  dark=!game;
  darkBtn.setVisibility(game?View.GONE:View.VISIBLE);
  steam.setText(game?"KDE로 전환":"Steam 열기");
  paint();
 }
 protected void onNewIntent(Intent i){super.onNewIntent(i);setIntent(i);read(i);pointer.open(prefs.getString("pointer",""));if(!i.hasExtra("pointer")){connect();startLink();}}
 protected void onResume(){super.onResume();pointer.open(prefs.getString("pointer","")); connect();startLink();}
 public void onWindowFocusChanged(boolean f){super.onWindowFocusChanged(f);if(f){getWindow().setDecorFitsSystemWindows(false);WindowInsetsController bars=getWindow().getInsetsController();if(bars!=null){bars.setSystemBarsBehavior(2);bars.hide(WindowInsets.Type.systemBars());}}}
 protected void onPause(){pointer.stop();link++;audioId++;generation++;ui.removeCallbacks(hide);super.onPause();}
 void connect(){
  int id=++generation; String url=base+"live/"+prefs.getInt("quality6",1);
  if(base.isEmpty()){waiting();return;}
  show();status.setText("DeckGlass    ·    USB 연결 중…");
  new Thread(()->{
   HttpURLConnection c=null;
   try{
    c=(HttpURLConnection)new URL(url).openConnection(Proxy.NO_PROXY);c.setInstanceFollowRedirects(false);c.setConnectTimeout(3000);c.setReadTimeout(9000);
    DataInputStream in=new DataInputStream(new BufferedInputStream(c.getInputStream(),131072));
    int prevW=0,prevH=0;long lastDecode=0,stamp=0,last=0,ackAt=0;long start=SystemClock.elapsedRealtime();int count=0;boolean first=true;AtomicBoolean pending=new AtomicBoolean();
    while(id==generation){
     String line=in.readLine();if(line==null)throw new EOFException();
     if(line.startsWith("X-Time: "))stamp=Long.parseLong(line.substring(8));
     if(!line.startsWith("Content-Length: "))continue;
     int n=Integer.parseInt(line.substring(16));if(n<1||n>16000000||!"".equals(in.readLine()))throw new IOException();
     byte[] data=new byte[n];in.readFully(data);if(id==generation)lastVideo=SystemClock.elapsedRealtime();
     if(last==stamp)continue;last=stamp;
     if(in.available()>65536&&SystemClock.elapsedRealtime()-lastDecode<35)continue;
     lastDecode=SystemClock.elapsedRealtime();
     if(id!=generation||pending.getAndSet(true))continue;
     Bitmap frame=BitmapFactory.decodeByteArray(data,0,n);if(frame==null)throw new IOException();
     long now=SystemClock.elapsedRealtime();count++;
     String info=null;
     boolean changed=frame.getWidth()!=prevW||frame.getHeight()!=prevH;
     if(changed){prevW=frame.getWidth();prevH=frame.getHeight();count=0;start=now;}
     if(changed||first||now-start>=1000){
      info=(gameExternal?"게임 모드 외부 화면  ·  수신 ":game?"게임 모드 복제  ·  수신 ":"외부 화면  ·  수신 ")+frame.getWidth()+" × "+frame.getHeight()+(changed||first?"":"  ·  "+Math.round(1000.0*count/(now-start))+" fps");
      if(!first){count=0;start=now;}first=false;
     }
     String label=info;
     if(label!=null)android.util.Log.i("DeckGlass",label);
     long sample=now-ackAt>300?stamp:0;if(sample>0)ackAt=now;
     String endpoint=base+"ack/"+sample;
     runOnUiThread(()->{if(id==generation&&image.getDisplay()!=null){if(welcome.getVisibility()!=View.GONE){welcome.setVisibility(View.GONE);show();}image.setImageBitmap(frame);
     if(sample>0)image.postOnAnimation(()->new Thread(()->{
      try{HttpURLConnection a=(HttpURLConnection)new URL(endpoint).openConnection(Proxy.NO_PROXY);a.setInstanceFollowRedirects(false);a.setConnectTimeout(1500);a.setReadTimeout(1500);a.getResponseCode();a.disconnect();}catch(Exception ignored){}
     }).start());if(label!=null){String text=label+"\n출력 "+image.getWidth()+" × "+image.getHeight()+"  ·  패널 "+Math.round(image.getDisplay().getRefreshRate())+" Hz";status.setText(text);if(changed){show();android.util.Log.i("DeckGlass",text.replace("\n"," / "));}}}pending.set(false);});
    }
   }catch(Exception e){runOnUiThread(()->{if(id==generation){ui.removeCallbacks(hide);image.setImageDrawable(null);waiting();panel.setVisibility(View.VISIBLE);status.setText("DeckGlass    ·    스팀덱 USB를 다시 연결해 줘");}});}
   finally{if(c!=null)c.disconnect();}
  }).start();
 }
}



