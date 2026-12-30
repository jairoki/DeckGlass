$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$env:JAVA_HOME=(Resolve-Path build/jdk17*).Path
$env:Path="$env:JAVA_HOME\bin;$PWD\build\android-14;$env:Path"
$jar="$PWD\build\android-34\android.jar"
New-Item -Force -ItemType Directory build/externalclasses | Out-Null
aapt2.exe compile --dir res -o build/res.zip
aapt2.exe link -o build/app.apk -I $jar --manifest External/AndroidManifest.xml build/res.zip
javac -encoding UTF-8 -source 8 -target 8 -classpath $jar -d build/externalclasses External/android/Monitor.java External/android/GlassView.java External/android/Pointer.java
jar cf build/all.jar -C build/externalclasses .
java -cp build/android-14/lib/d8.jar com.android.tools.r8.D8 --min-api 28 --lib $jar --output build build/all.jar
jar uf build/app.apk -C build classes.dex
zipalign.exe -f 4 build/app.apk build/aligned.apk
if(!(Test-Path build/key.p12)){
 [guid]::NewGuid().ToString('N') | Set-Content -Encoding ascii build/keypass
 keytool -genkeypair -keystore build/key.p12 -storepass:file build/keypass -alias deckglass -keyalg RSA -keysize 3072 -validity 10000 -dname CN=DeckGlass
}
java -jar build/android-14/lib/apksigner.jar sign --ks build/key.p12 --ks-pass file:build/keypass --out DeckGlass-1.5.apk build/aligned.apk
java -jar build/android-14/lib/apksigner.jar verify -v DeckGlass-1.5.apk
