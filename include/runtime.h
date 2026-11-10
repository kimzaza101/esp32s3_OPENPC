#pragma once
#include <Arduino.h>
#include <ArduinoJson.h>
#include <Preferences.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include "core.h"

struct Config {
    String ssid, wifiPassword, botToken, agentHost, agentKey, agentCa, telegramCa;
    String credential, targetSid;
    int64_t chatId=0, userId=0;
    uint16_t agentPort=8443, keyIntervalMs=100;
    bool pin=true;
    std::array<uint8_t,6> mac{};
};
bool loadVault(Config& config);
void provisionWindow();
bool vaultProtected();
void logVaultProtectionStatus();
bool loadAttemptLatch();
bool setAttemptLatch(bool value);
void beginWifi(const Config& config);
void tickWifi();
void beginWol(const Config& config);
bool startWol(uint32_t now);
void tickWol(uint32_t now);
void cancelWol();
bool wolBusy();
bool wolFailed();
void beginHid();
bool hidReady();
bool hidLedsKnown();
bool hidNumLock();
bool hidCapsLock();
void hidEnableNumLock();
bool startHid(const Config& config,uint32_t now);
void tickHid(uint32_t now);
void cancelHid();
bool hidBusy();
bool hidDone();
bool hidFailed();
uint32_t hidConnectionGeneration();

enum class CommandKind { Wake, Status, Login, WakeLogin, Cancel, Help };
struct Command { CommandKind kind; char argument[48]; };
struct Notice { char text[640]; };
extern QueueHandle_t commandQueue,noticeQueue,evidenceQueue;
extern const Config* activeConfig;
void notifyUser(const String& text);
void networkTask(void* ignored);
void tickController(const Config& config,uint32_t now);
void handleCommand(const Config& config,const Command& command,uint32_t now);
