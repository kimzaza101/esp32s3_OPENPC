#pragma once
#include <cstdint>
#include <cstddef>
namespace settings {
constexpr uint32_t ProvisionWindowMs = 30000;
constexpr uint32_t BootTimeoutMs = 180000;
constexpr uint32_t ConfirmTimeoutMs = 90000;
constexpr uint32_t VerifyTimeoutMs = 45000;
constexpr uint32_t SnapshotMaxAgeMs = 7000;
constexpr uint32_t WakeCooldownMs = 30000;
constexpr size_t VaultMaxBytes = 12288;
constexpr uint16_t AgentPort = 8443;
}
