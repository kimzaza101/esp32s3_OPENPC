#include "core.h"
#include "runtime.h"
#include "WiFi.h"
#include <cassert>
#include <iostream>
#include <cstdlib>
// Return a regular test failure instead of opening Windows' native crash dialog.
#undef assert
#define assert(condition) do { if(!(condition)) { std::cerr<<"Check failed at line "<<__LINE__<<": "<<#condition<<"\n";std::exit(1); } } while(false)
QueueHandle_t evidenceQueue=nullptr;FakeWifi WiFi;
static Evidence pending{};static bool have=false,latch=false,usb=true,storage=true;
static bool typing=false,finished=false;static int typeCount=0;static uint32_t generation=0;
static std::vector<std::string> notices;
int xQueueReceive(QueueHandle_t,void* out,int){if(!have)return 0;*static_cast<Evidence*>(out)=pending;have=false;return 1;}
bool loadAttemptLatch(){return latch;}bool setAttemptLatch(bool v){if(!storage)return false;latch=v;return true;}
bool hidReady(){return usb;}bool hidLedsKnown(){return true;}bool hidNumLock(){return true;}
bool hidCapsLock(){return false;}void hidEnableNumLock(){}
bool startHid(const Config&,uint32_t){++typeCount;typing=true;return true;}
void cancelHid(){typing=false;}bool hidBusy(){return typing;}bool hidDone(){return finished;}
bool hidFailed(){return false;}uint32_t hidConnectionGeneration(){return generation;}
bool startWol(uint32_t){return true;}bool wolBusy(){return false;}bool wolFailed(){return false;}void cancelWol(){}
void notifyUser(const String& s){notices.push_back(s);}
static Evidence evidence(uint32_t at){Evidence e{};e.valid=true;e.receivedMs=at;e.sessionId=1;e.mayConfirm=true;
    std::strcpy(e.boot,"11111111-1111-1111-1111-111111111111");
    std::strcpy(e.epoch,"22222222-2222-2222-2222-222222222222");return e;}
static void feed(const Config& c,Evidence e,uint32_t now){pending=e;have=true;tickController(c,now);}
static void command(const Config& c,CommandKind kind,uint32_t now,const char* arg=""){
    Command cmd{kind,{}};std::strncpy(cmd.argument,arg,sizeof(cmd.argument)-1);handleCommand(c,cmd,now);}
int main(int argc,char** argv){
    std::string scenario=argc>1?argv[1]:"core";Config config;
    if(scenario=="core"){
        std::array<uint8_t,6> mac{};assert(parseMac("02:ab:01:23:45:67",mac));
        for(auto invalid:{"", "01:00:00:00:00:01","00:00:00:00:00:00","ff:ff:ff:ff:ff:ff","02-ab-01-23-45-67","02:zz:01:23:45:67"})assert(!parseMac(invalid,mac));
        assert(parseMac("02:ab:01:23:45:67",mac));auto p=magicPacket(mac);assert(p.size()==102);
        for(size_t i=0;i<102;++i)assert(p[i]==(i<6?255:mac[(i-6)%6]));
        assert(broadcastAddress(0xc0a80115,0xffffff00)==0xc0a801ff);
        assert(broadcastAddress(0x0a050301,0xfffffe00)==0x0a0503ff);
        assert(validCredential("012345",true));assert(!validCredential("12\n3",true));
        assert(!validCredential("๑๒๓",true));assert(!validCredential("12a",true));assert(!validCredential("",true));
        assert(validCredential("Az !@#$%^&*()_+{}:\"<>?~|",false));assert(!validCredential("\t",false));
        assert(!validCredential(std::string(129,'x'),false));
        assert(elapsed(5,0xfffffff0,20));assert(!elapsed(5,0xfffffff0,22));
        Evidence e=evidence(100);assert(canType(e,100,true,false,true));
        assert(!canType(e,7100,true,false,true));assert(!canType(e,100,false,false,true));
        assert(!canType(e,100,true,true,true));assert(!canType(e,100,true,false,false));
        e.unlockedTarget=true;assert(!canType(e,100,true,false,true));
        std::cout<<"core cases passed\n";return 0;
    }
    if(scenario=="reboot-latch")latch=true;
    command(config,CommandKind::Help,100);feed(config,evidence(100),100);
    command(config,CommandKind::Login,100);
    if(scenario=="reboot-latch"){assert(typeCount==0);assert(notices.back().find("latched")!=std::string::npos);return 0;}
    const char* nonce="11111111111111111111111111111111";
    assert(notices.back().find(nonce)!=std::string::npos);
    if(scenario=="cancel"){command(config,CommandKind::Cancel,200);}
    else if(scenario=="stale"){feed(config,evidence(100),8000);}
    else if(scenario=="session-change"){auto e=evidence(200);e.sessionId=2;feed(config,e,200);}
    else if(scenario=="usb-reconnect"){generation=2;}
    else if(scenario=="storage-failure"){storage=false;}
    command(config,CommandKind::Login,300,scenario=="wrong-nonce"?"wrong":nonce);
    if(scenario=="success"){
        assert(typeCount==1&&latch);finished=true;typing=false;tickController(config,400);
        auto e=evidence(500);e.unlockedTarget=true;e.shellPresent=true;e.mayConfirm=false;
        std::strcpy(e.epoch,"33333333-3333-3333-3333-333333333333");feed(config,e,500);
        assert(latch);e.receivedMs=2500;feed(config,e,2500);
        assert(!latch);assert(notices.back().find("LOGIN_SUCCESS")!=std::string::npos);
        command(config,CommandKind::Login,2600,nonce);assert(typeCount==1);
    }else if(scenario=="timeout-latch"){
        assert(typeCount==1&&latch);finished=true;typing=false;tickController(config,400);tickController(config,46000);
        command(config,CommandKind::Login,46100);assert(typeCount==1&&latch);
    }else assert(typeCount==0);
    std::cout<<scenario<<" passed\n";
}
