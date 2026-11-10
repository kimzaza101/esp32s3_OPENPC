#include "runtime.h"
#include "config.h"
#include <WiFi.h>
#include <WiFiUdp.h>
static WiFiUDP udp;
static std::array<uint8_t,102> packet;
static uint32_t previous=0,nextSend=0;
static bool everSent=false,failed=false;
static uint8_t remaining=0;
void beginWol(const Config& c){packet=magicPacket(c.mac);}
bool startWol(uint32_t now){
    if(remaining||WiFi.status()!=WL_CONNECTED||(everSent&&!elapsed(now,previous,settings::WakeCooldownMs)))return false;
    previous=now;everSent=true;remaining=3;nextSend=now;failed=false;return true;
}
void tickWol(uint32_t now){
    if(!remaining||int32_t(now-nextSend)<0)return;
    if(WiFi.status()!=WL_CONNECTED){remaining=0;failed=true;return;}
    IPAddress ip=WiFi.localIP(),mask=WiFi.subnetMask();
    IPAddress broadcast(broadcastAddress(uint32_t(ip),uint32_t(mask)));
    bool ok=udp.beginPacket(broadcast,9)==1;
    if(ok)ok=udp.write(packet.data(),packet.size())==packet.size()&&udp.endPacket()==1;
    if(!ok){remaining=0;failed=true;Serial.println("WOL send failed");return;}
    Serial.println("WOL packet sent");--remaining;nextSend=now+250;
}
bool wolBusy(){return remaining>0;}
void cancelWol(){remaining=0;}
bool wolFailed(){return failed;}
