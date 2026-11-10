#include "runtime.h"
#include "config.h"
#include <WiFi.h>
#include <esp_system.h>
enum class Job { Idle, Wake, Await, Typing, Verify };
static Job job=Job::Idle;
static PcState state=PcState::UNKNOWN;
static Evidence latest{},armed{};
static uint32_t since=0,usbGeneration=0,lastVerified=0;
static bool loginAfterWake=false,attemptLatched=true,numLockRequested=false;
static char confirmation[33]={};
static unsigned int successes=0;
static void change(PcState s,const String& reason){state=s;notifyUser(String(stateName(s))+"\n"+reason);}
static void stop(PcState s,const String& reason){
    if(job==Job::Wake)cancelWol();
    if(hidBusy())cancelHid();
    confirmation[0]=0;job=Job::Idle;loginAfterWake=false;
    change(s,reason);
}
static void challenge(const Config& c,uint32_t now){
    if(attemptLatched){notifyUser("Login blocked: previous attempt remains latched. Verify PC and reset via local UART.");return;}
    if(!canType(latest,now,hidReady(),attemptLatched,validCredential(c.credential.c_str(),c.pin))){
        notifyUser("Cannot arm: need fresh authenticated agent, locked target/logged-out console and HID connection. Login-screen focus is still unverified.");return;
    }
    if(!hidLedsKnown()){notifyUser("Cannot arm: no current keyboard LED report. Check USB and NumLock/CapsLock locally.");return;}
    if(c.pin&&!hidNumLock()){
        if(!numLockRequested){hidEnableNumLock();numLockRequested=true;notifyUser("Requested NumLock ON. Wait for LED acknowledgement, then /login again.");}
        return;
    }
    if(!c.pin&&hidCapsLock()){notifyUser("Cannot arm password: CapsLock is ON. Set US layout and CapsLock OFF locally.");return;}
    uint8_t bytes[16];esp_fill_random(bytes,sizeof(bytes));
    for(size_t i=0;i<16;++i)snprintf(confirmation+i*2,3,"%02x",bytes[i]);
    armed=latest;usbGeneration=hidConnectionGeneration();since=now;job=Job::Await;
    change(PcState::WINDOWS_NETWORK_READY,
        "Screen input is NOT verified. Inspect the actual console: correct account, "+
        String(c.pin?"numeric PIN provider, empty focused PIN field":"password provider, empty focused password field, US English layout")+
        ". Only after that send within 90s:\n/login "+confirmation+"\n/cancel cancels. No confirmation means no credential typing.");
}
void handleCommand(const Config& c,const Command& command,uint32_t now){
    static bool initialized=false;if(!initialized){attemptLatched=loadAttemptLatch();initialized=true;}
    if(command.kind==CommandKind::Help){notifyUser("/wake - WOL\n/status - evidence\n/login - request screen confirmation\n/login <nonce> - attest actual screen and type once\n/wake_login - WOL then wait for screen confirmation\n/cancel - stop pending work\n/help - commands");return;}
    if(command.kind==CommandKind::Status){
        notifyUser(String("last_job=")+stateName(state)+"\nWiFi="+(WiFi.status()==WL_CONNECTED?"up":"down")+
            "; USB="+(hidReady()?"ready":"not ready")+"; agent="+(fresh(latest,now)?"fresh":"unavailable/stale")+
            "; screen focus=unverified; attempt_latched="+(attemptLatched?"yes":"no")+
            "; target_unlocked="+(fresh(latest,now)&&latest.unlockedTarget?"yes":"unverified")+
            "; explorer="+(fresh(latest,now)&&latest.shellPresent?"present":"unverified"));return;
    }
    if(command.kind==CommandKind::Cancel){
        if(job==Job::Idle){notifyUser("No pending job. Sent WOL/keys cannot be undone.");return;}
        stop(PcState::UNKNOWN,"Cancelled. Already sent WOL/keys cannot be undone; an injection latch stays set.");return;
    }
    if(command.kind==CommandKind::Login&&strlen(command.argument)>0){
        if(job!=Job::Await||elapsed(now,since,settings::ConfirmTimeoutMs)||strcmp(command.argument,confirmation)!=0){
            notifyUser("Invalid/expired confirmation; no typing.");return;}
        // Bind attestation to the observed boot, console, lock epoch and USB connection.
        if(!sameSession(armed,latest)||usbGeneration!=hidConnectionGeneration()||
            !canType(latest,now,hidReady(),attemptLatched,true)){
            stop(PcState::UNKNOWN,"Evidence changed. Confirmation invalidated; no typing.");return;}
        confirmation[0]=0;
        if(!setAttemptLatch(true)){stop(PcState::UNKNOWN,"Cannot persist attempt latch; no typing.");return;}
        attemptLatched=true;
        change(PcState::WINDOWS_LOGIN_SCREEN_READY,"Readiness source: USER ATTESTATION only. No automatic secure-desktop detection.");
        if(!startHid(c,now)){stop(PcState::LOGIN_FAILED,"HID preflight failed; latch kept. Check locally.");return;}
        since=now;job=Job::Typing;change(PcState::LOGIN_IN_PROGRESS,"Typing once. No automatic credential retry.");return;
    }
    if(job!=Job::Idle){notifyUser("Job active. Use /status or /cancel.");return;}
    if(command.kind==CommandKind::Login){
        if(fresh(latest,now)&&latest.unlockedTarget&&latest.shellPresent){change(PcState::LOGIN_SUCCESS,"Target console is already unlocked and Explorer is present; no typing.");return;}
        numLockRequested=false;challenge(c,now);return;
    }
    if(command.kind==CommandKind::Wake||command.kind==CommandKind::WakeLogin){
        if(!startWol(now)){notifyUser("WOL refused: WiFi offline, cooldown or transmission active.");return;}
        loginAfterWake=command.kind==CommandKind::WakeLogin;numLockRequested=false;
        since=now;job=Job::Wake;change(PcState::WOL_SENT,"Broadcast requested. Power state is unverified.");
    }
}
void tickController(const Config& c,uint32_t now){
    Evidence incoming;
    if(xQueueReceive(evidenceQueue,&incoming,0)==pdTRUE)latest=incoming;
    if(job==Job::Idle)return;
    if(job==Job::Wake){
        if(wolFailed()){stop(PcState::UNKNOWN,"WOL transport failed.");return;}
        if(wolBusy())return;
        if(state==PcState::WOL_SENT)change(PcState::PC_BOOTING,"WOL sent; waiting for authenticated Windows Agent. Boot is not yet proven.");
        if(fresh(latest,now)){
            if(latest.unlockedTarget&&latest.shellPresent){stop(PcState::LOGIN_SUCCESS,"Agent observed target console unlocked with Explorer; no typing needed.");return;}
            if(!loginAfterWake){stop(PcState::WINDOWS_NETWORK_READY,"Windows Agent responded. Login screen/focus is unverified.");return;}
            if(latest.mayConfirm&&hidReady()){
                // Challenge once. NumLock may require a later explicit /login.
                job=Job::Idle;challenge(c,now);return;
            }
        }
        if(elapsed(now,since,settings::BootTimeoutMs))stop(PcState::UNKNOWN,"No usable agent within 180s. Offline/S5/boot failure cannot be distinguished; no credential sent.");
    }else if(job==Job::Await){
        if(!fresh(latest,now)||!sameSession(armed,latest)||usbGeneration!=hidConnectionGeneration()||
            !hidReady()||elapsed(now,since,settings::ConfirmTimeoutMs))
            stop(PcState::UNKNOWN,"Confirmation expired or evidence/USB changed; no typing.");
    }else if(job==Job::Typing){
        // Stop before further keys on loss/change; never restart a partial credential.
        // A PIN provider can unlock immediately on the last digit, before Enter.
        bool sameConsole=latest.valid&&strcmp(armed.boot,latest.boot)==0&&armed.sessionId==latest.sessionId;
        if(!fresh(latest,now)||!sameConsole||usbGeneration!=hidConnectionGeneration()){
            stop(PcState::UNKNOWN,"Evidence/USB lost during typing. Attempt latched; inspect locally.");return;}
        if(latest.unlockedTarget){
            cancelHid();job=Job::Verify;since=now;successes=0;lastVerified=latest.receivedMs;return;
        }
        if(!sameSession(armed,latest)||!latest.mayConfirm){
            stop(PcState::UNKNOWN,"Console state changed during typing. Attempt latched.");return;
        }
        if(hidFailed()){stop(PcState::LOGIN_FAILED,"HID interrupted; attempt latched.");return;}
        if(hidDone()){job=Job::Verify;since=now;successes=0;lastVerified=latest.receivedMs;}
    }else if(job==Job::Verify){
        if(fresh(latest,now)&&latest.receivedMs!=lastVerified){
            lastVerified=latest.receivedMs;
            bool ok=strcmp(armed.boot,latest.boot)==0&&armed.sessionId==latest.sessionId&&latest.unlockedTarget&&latest.shellPresent;
            successes=ok?successes+1:0;
            if(successes>=2){
                if(!setAttemptLatch(false)){stop(PcState::UNKNOWN,"Login observed but latch storage failed. Inspect locally.");return;}
                attemptLatched=false;stop(PcState::LOGIN_SUCCESS,"Agent verified target SID on unlocked physical console and Explorer in two fresh samples. Desktop rendering is not observed.");return;
            }
        }
        if(elapsed(now,since,settings::VerifyTimeoutMs))stop(PcState::UNKNOWN,"Login result not confirmed after 45s. No retry; attempt remains latched.");
    }
}
