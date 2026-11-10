#pragma once
#include "core.h"
#include <cstring>
#include <string>
#include <vector>
#include <cstdint>
class String : public std::string {
public:
    using std::string::string;
    String(const std::string& v):std::string(v){}
    void toCharArray(char* dst,size_t n)const{if(n){std::strncpy(dst,c_str(),n-1);dst[n-1]=0;}}
};
struct Config {String credential="123456";bool pin=true;};
enum class CommandKind {Wake,Status,Login,WakeLogin,Cancel,Help};
struct Command {CommandKind kind;char argument[48]={};};
using QueueHandle_t=void*;
extern QueueHandle_t evidenceQueue;
constexpr int pdTRUE=1;
int xQueueReceive(QueueHandle_t,void*,int);
bool loadAttemptLatch();bool setAttemptLatch(bool);
bool hidReady();bool hidLedsKnown();bool hidNumLock();bool hidCapsLock();
void hidEnableNumLock();bool startHid(const Config&,uint32_t);void cancelHid();
bool hidBusy();bool hidDone();bool hidFailed();uint32_t hidConnectionGeneration();
bool startWol(uint32_t);bool wolBusy();bool wolFailed();void cancelWol();
void notifyUser(const String&);
void handleCommand(const Config&,const Command&,uint32_t);void tickController(const Config&,uint32_t);
