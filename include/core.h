#pragma once
#include <array>
#include <cstdint>
#include <string>

enum class PcState { PC_OFFLINE, WOL_SENT, PC_BOOTING, WINDOWS_NETWORK_READY,
    WINDOWS_LOGIN_SCREEN_READY, LOGIN_IN_PROGRESS, LOGIN_SUCCESS, LOGIN_FAILED, UNKNOWN };
const char* stateName(PcState state);
bool parseMac(const std::string& value, std::array<uint8_t, 6>& mac);
std::array<uint8_t, 102> magicPacket(const std::array<uint8_t, 6>& mac);
uint32_t broadcastAddress(uint32_t ip, uint32_t mask);
bool validCredential(const std::string& value, bool numericPin);
bool elapsed(uint32_t now, uint32_t since, uint32_t duration);

struct Evidence {
    bool valid = false;
    uint32_t receivedMs = 0;
    uint32_t sessionId = 0;
    bool unlockedTarget = false;
    bool shellPresent = false;
    bool mayConfirm = false;
    char boot[40] = {};
    char epoch[40] = {};
};
bool fresh(const Evidence& e, uint32_t now);
bool sameSession(const Evidence& a, const Evidence& b);
bool canType(const Evidence& e, uint32_t now, bool usbReady, bool latched,
             bool credentialValid);
