#include "runtime.h"
#include <USB.h>
#include <USBHID.h>
#include <USBHIDKeyboard.h>
#include <mbedtls/platform_util.h>
static USBHIDKeyboard keyboard;
static USBHID hid;
static portMUX_TYPE ledMux=portMUX_INITIALIZER_UNLOCKED;
static bool ledKnown=false,numLock=false,capsLock=false;
static bool running=false,done=false,failed=false,keyDown=false,lastReady=false,numericPin=true;
static uint32_t nextKey=0,started=0,connectionGeneration=0;
static uint16_t interval=100;
static char buffer[129]={};static size_t indexKey=0,length=0;
static void leds(void*,esp_event_base_t,int32_t,void* data){
    auto event=static_cast<arduino_usb_hid_keyboard_event_data_t*>(data);
    portENTER_CRITICAL(&ledMux);ledKnown=true;numLock=event->numlock;capsLock=event->capslock;
    portEXIT_CRITICAL(&ledMux);
}
void beginHid(){USB.usbAttributes(0x80);keyboard.onEvent(ARDUINO_USB_HID_KEYBOARD_LED_EVENT,leds);keyboard.begin();USB.begin();}
bool hidReady(){return hid.ready();}
bool hidLedsKnown(){portENTER_CRITICAL(&ledMux);bool x=ledKnown;portEXIT_CRITICAL(&ledMux);return x;}
bool hidNumLock(){portENTER_CRITICAL(&ledMux);bool x=numLock;portEXIT_CRITICAL(&ledMux);return x;}
bool hidCapsLock(){portENTER_CRITICAL(&ledMux);bool x=capsLock;portEXIT_CRITICAL(&ledMux);return x;}
void hidEnableNumLock(){keyboard.pressRaw(0x53);keyboard.releaseAll();}
static void wipe(){mbedtls_platform_zeroize(buffer,sizeof(buffer));}
void cancelHid(){keyboard.releaseAll();running=false;done=false;failed=true;wipe();}
bool startHid(const Config& c,uint32_t now){
    if(running||!hidReady()||!hidLedsKnown()||!validCredential(c.credential.c_str(),c.pin)||
        (c.pin?!hidNumLock():hidCapsLock()))return false;
    c.credential.toCharArray(buffer,sizeof(buffer));length=c.credential.length();indexKey=0;
    numericPin=c.pin;interval=c.keyIntervalMs;started=now;nextKey=now;keyDown=false;
    running=true;done=false;failed=false;return true;
}
void tickHid(uint32_t now){
    bool ready=hidReady();
    if(ready!=lastReady){++connectionGeneration;lastReady=ready;
        if(!ready){portENTER_CRITICAL(&ledMux);ledKnown=false;portEXIT_CRITICAL(&ledMux);}}
    if(!running)return;
    if(!ready||elapsed(now,started,35000)||(numericPin?!hidNumLock():hidCapsLock())){cancelHid();return;}
    if(int32_t(now-nextKey)<0)return;
    if(keyDown){keyboard.releaseAll();keyDown=false;++indexKey;nextKey=now+interval;
        // Numeric Windows Hello PIN normally auto-submits. Never send Enter to a newly unlocked desktop.
        if(indexKey>length||(numericPin&&indexKey==length)){running=false;done=true;wipe();}return;}
    size_t ok=0;
    if(indexKey==length)ok=keyboard.press(KEY_RETURN);
    else if(numericPin){char c=buffer[indexKey];ok=keyboard.pressRaw(c=='0'?0x62:0x59+(c-'1'));}
    else ok=keyboard.press(static_cast<uint8_t>(buffer[indexKey]));
    if(!ok){cancelHid();return;}
    keyDown=true;nextKey=now+30;
}
bool hidBusy(){return running;}
bool hidDone(){return done;}
bool hidFailed(){return failed;}
uint32_t hidConnectionGeneration(){return connectionGeneration;}
