#include "core.h"
#include "config.h"
#include <cstdio>
#include <cstring>
const char* stateName(PcState s) {
    switch (s) {
#define S(n) case PcState::n: return #n
        S(PC_OFFLINE); S(WOL_SENT); S(PC_BOOTING); S(WINDOWS_NETWORK_READY);
        S(WINDOWS_LOGIN_SCREEN_READY); S(LOGIN_IN_PROGRESS); S(LOGIN_SUCCESS);
        S(LOGIN_FAILED); S(UNKNOWN);
#undef S
    }
    return "UNKNOWN";
}
bool parseMac(const std::string& v, std::array<uint8_t,6>& mac) {
    if (v.size()!=17) return false;
    auto hex=[](char c)->int { if(c>='0'&&c<='9')return c-'0'; if(c>='a'&&c<='f')return c-'a'+10;
        if(c>='A'&&c<='F')return c-'A'+10;
        return -1; };
    for(size_t i=0;i<6;++i) {
        int a=hex(v[3*i]),b=hex(v[3*i+1]);
        if(a<0||b<0||(i<5&&v[3*i+2]!=':'))return false;
        mac[i]=uint8_t(a*16+b);
    }
    bool allZero=true,allFF=true;
    for(auto b:mac){allZero &= b==0; allFF &= b==255;}
    return !allZero&&!allFF&&!(mac[0]&1);
}
std::array<uint8_t,102> magicPacket(const std::array<uint8_t,6>& mac) {
    std::array<uint8_t,102> out{};
    for(size_t i=0;i<6;++i)out[i]=255;
    for(size_t i=6;i<out.size();++i)out[i]=mac[(i-6)%6];
    return out;
}
uint32_t broadcastAddress(uint32_t ip,uint32_t mask){return ip|~mask;}
bool validCredential(const std::string& v,bool pin) {
    if(v.empty()||v.size()>128 || (pin && v.size()>32))return false;
    for(unsigned char c:v) if(pin ? (c<'0'||c>'9') : (c<32||c>126))return false;
    return true;
}
bool elapsed(uint32_t now,uint32_t since,uint32_t duration){return uint32_t(now-since)>=duration;}
bool fresh(const Evidence& e,uint32_t now){return e.valid&&!elapsed(now,e.receivedMs,settings::SnapshotMaxAgeMs);}
bool sameSession(const Evidence& a,const Evidence& b){return a.valid&&b.valid&&a.sessionId==b.sessionId&&
    std::strcmp(a.boot,b.boot)==0&&std::strcmp(a.epoch,b.epoch)==0;}
bool canType(const Evidence& e,uint32_t now,bool usb,bool latched,bool credential) {
    return fresh(e,now)&&e.mayConfirm&&!e.unlockedTarget&&usb&&!latched&&credential;
}
