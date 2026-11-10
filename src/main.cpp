#include "runtime.h"
static Config config;
void setup(){
    Serial.begin(115200);logVaultProtectionStatus();provisionWindow();
    if(!loadVault(config)){Serial.println("No usable vault. Provision locally; reset to reopen UART window.");return;}
    commandQueue=xQueueCreate(8,sizeof(Command));noticeQueue=xQueueCreate(12,sizeof(Notice));
    evidenceQueue=xQueueCreate(1,sizeof(Evidence));
    if(!commandQueue||!noticeQueue||!evidenceQueue){Serial.println("Queue allocation failed");return;}
    activeConfig=&config;beginHid();beginWol(config);beginWifi(config);
    if(xTaskCreate(networkTask,"network",16384,nullptr,1,nullptr)!=pdPASS){
        activeConfig=nullptr;Serial.println("Network task creation failed");return;}
    notifyUser(vaultProtected()?"Controller online. Pending commands discarded after restart; no automatic login resume.":
        "LAB BUILD online: vault is not protected against physical flash access. Use test credentials only.");
}
void loop(){
    if(!activeConfig){delay(100);return;}
    tickWifi();uint32_t now=millis();tickWol(now);
    // Cancel/evidence gates run before the next credential key.
    tickController(config,now);
    Command command;if(xQueueReceive(commandQueue,&command,0)==pdTRUE)handleCommand(config,command,now);
    tickHid(now);delay(2);
}
