#include "runtime.h"
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <esp_system.h>
#include <time.h>

QueueHandle_t commandQueue=nullptr,noticeQueue=nullptr,evidenceQueue=nullptr;
const Config* activeConfig=nullptr;
void notifyUser(const String& text){Notice n{};text.toCharArray(n.text,sizeof(n.text));
    if(xQueueSend(noticeQueue,&n,0)!=pdTRUE)Serial.println("Notification queue full; query /status");}
static String nonce(){uint8_t raw[16];esp_fill_random(raw,sizeof(raw));String s;s.reserve(32);
    for(auto b:raw){char hex[3];snprintf(hex,sizeof(hex),"%02x",b);s+=hex;}return s;}
// One worker owns all TLS objects; HID and control loop remain responsive.
static bool post(const String& url,const String& ca,const String& payload,
                 DynamicJsonDocument& result,const String& auth=""){
    if(WiFi.status()!=WL_CONNECTED||time(nullptr)<1700000000)return false;
    WiFiClientSecure client;client.setCACert(ca.c_str());client.setHandshakeTimeout(4);
    HTTPClient http;http.setConnectTimeout(2000);http.setTimeout(2500);http.useHTTP10(true);
    if(!http.begin(client,url))return false;
    http.addHeader("Content-Type","application/json");
    if(!auth.isEmpty())http.addHeader("Authorization","Bearer "+auth);
    int code=http.POST(payload);
    if(code!=200||http.getSize()>16384){http.end();return false;}
    // Stream into a bounded JSON arena; never log URLs (bot token) or response bodies.
    auto error=deserializeJson(result,http.getStream());http.end();return !error;
}
static bool telegramCall(const Config& c,const char* method,const String& data,DynamicJsonDocument& result){
    return post("https://api.telegram.org/bot"+c.botToken+"/"+method,c.telegramCa,data,result)&&
        result["ok"].as<bool>();
}
static bool sendNotice(const Config& c,const Notice& n){
    StaticJsonDocument<1024> body;body["chat_id"]=c.chatId;body["text"]=n.text;
    String out;serializeJson(body,out);DynamicJsonDocument response(2048);
    return telegramCall(c,"sendMessage",out,response);
}
static bool pollAgent(const Config& c,Evidence& e){
    String challenge=nonce();StaticJsonDocument<128> body;body["nonce"]=challenge;
    String payload;serializeJson(body,payload);DynamicJsonDocument response(2048);
    if(!post("https://"+c.agentHost+":"+String(c.agentPort)+"/v1/status",c.agentCa,payload,response,c.agentKey))return false;
    if(response["schema"]!=1||response["nonce"].as<String>()!=challenge||
        response["target_sid"].as<String>()!=c.targetSid)return false;
    String boot=response["boot_id"]|"",epoch=response["epoch"]|"";
    if(boot.length()!=36||epoch.length()!=36||!response["session_id"].is<uint32_t>())return false;
    e={};e.valid=true;e.receivedMs=millis();e.sessionId=response["session_id"];
    boot.toCharArray(e.boot,sizeof(e.boot));epoch.toCharArray(e.epoch,sizeof(e.epoch));
    String state=response["session_state"]|"unknown";
    e.unlockedTarget=state=="unlocked_target";e.shellPresent=response["shell_present"]==true;
    e.mayConfirm=(state=="locked_target"||state=="logged_out");return true;
}
static bool pollTelegram(const Config& c,int64_t& offset,bool& baseline){
    StaticJsonDocument<256> request;
    request["offset"]=baseline?offset:int64_t(-1);request["timeout"]=0;request["limit"]=1;
    request.createNestedArray("allowed_updates").add("message");
    String payload;serializeJson(request,payload);DynamicJsonDocument response(16384);
    if(!telegramCall(c,"getUpdates",payload,response))return false;
    for(JsonObject update:response["result"].as<JsonArray>()){
        int64_t id=update["update_id"]|int64_t(0);
        if(baseline&&id<offset)continue;
        offset=id+1;
        if(!baseline)continue; // Discard queued work on reboot, even if its timestamp is recent.
        JsonObject message=update["message"];
        if(message["chat"]["id"].as<int64_t>()!=c.chatId||
            message["from"]["id"].as<int64_t>()!=c.userId||
            message["chat"]["type"].as<String>()!="private"||message["from"]["is_bot"]==true)continue;
        int64_t age=int64_t(time(nullptr))-message["date"].as<int64_t>();
        if(age< -5||age>30)continue;
        String input=message["text"]|"";if(input.length()>100)continue;
        input.trim();int split=input.indexOf(' ');
        String name=split<0?input:input.substring(0,split),argument=split<0?"":input.substring(split+1);
        Command command{};
        if(name=="/wake")command.kind=CommandKind::Wake;
        else if(name=="/wake_login")command.kind=CommandKind::WakeLogin;
        else if(name=="/status")command.kind=CommandKind::Status;
        else if(name=="/login")command.kind=CommandKind::Login;
        else if(name=="/cancel")command.kind=CommandKind::Cancel;
        else if(name=="/help"||name=="/start")command.kind=CommandKind::Help;
        else continue;
        static uint32_t last=0;static bool seen=false;
        if(command.kind!=CommandKind::Cancel&&seen&&!elapsed(millis(),last,1500))continue;
        // Persist accepted commands BEFORE side effects; unauthorized spam does not wear NVS.
        Preferences p;if(!p.begin("telegram",false))return false;
        bool persisted=p.putLong64("offset",offset)==sizeof(int64_t);p.end();
        if(!persisted)return false;
        seen=true;last=millis();argument.trim();argument.toCharArray(command.argument,sizeof(command.argument));
        xQueueSend(commandQueue,&command,0);
    }
    baseline=true;return true;
}
void networkTask(void*){
    const Config& c=*activeConfig;
    configTime(0,0,"pool.ntp.org","time.cloudflare.com");
    Preferences p;int64_t offset=0;if(p.begin("telegram",true)){offset=p.getLong64("offset",0);p.end();}
    bool baseline=false,havePending=false;Notice pending{};uint32_t failures=0;
    uint32_t lastAgent=millis()-2000,lastTelegram=millis()-1000,lastNotice=0;
    for(;;){
        if(WiFi.status()!=WL_CONNECTED||time(nullptr)<1700000000){vTaskDelay(pdMS_TO_TICKS(100));continue;}
        uint32_t now=millis();
        if(elapsed(now,lastAgent,2000)){
            lastAgent=now;Evidence e{};
            if(!pollAgent(c,e)){e.valid=false;e.receivedMs=millis();}
            xQueueOverwrite(evidenceQueue,&e);
        }
        if(elapsed(millis(),lastTelegram,1000+std::min<uint32_t>(failures,6)*1000)){
            lastTelegram=millis();if(pollTelegram(c,offset,baseline))failures=0;else ++failures;
        }
        if(!havePending)havePending=xQueueReceive(noticeQueue,&pending,0)==pdTRUE;
        if(havePending&&elapsed(millis(),lastNotice,3000)){
            lastNotice=millis();if(sendNotice(c,pending))havePending=false;
        }
        vTaskDelay(pdMS_TO_TICKS(20));
    }
}
