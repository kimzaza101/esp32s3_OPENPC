#include "runtime.h"
#include <WiFi.h>
static uint32_t lastTry=0;
void beginWifi(const Config& c){WiFi.mode(WIFI_STA);WiFi.persistent(false);WiFi.setAutoReconnect(true);
    WiFi.begin(c.ssid.c_str(),c.wifiPassword.c_str());lastTry=millis();}
void tickWifi(){if(WiFi.status()!=WL_CONNECTED&&elapsed(millis(),lastTry,15000)){
    lastTry=millis();WiFi.reconnect();}}
