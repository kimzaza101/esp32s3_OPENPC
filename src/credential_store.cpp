#include "runtime.h"
#include "config.h"
#include <esp_partition.h>
#include <esp_flash_encrypt.h>
#include <esp_efuse.h>
#include <esp_efuse_table.h>
#include <mbedtls/platform_util.h>

bool vaultProtected(){
    auto p=esp_partition_find_first(ESP_PARTITION_TYPE_DATA,
        static_cast<esp_partition_subtype_t>(0x40),"vault");
    return esp_get_flash_encryption_mode()==ESP_FLASH_ENC_MODE_RELEASE&&
        esp_efuse_read_field_bit(ESP_EFUSE_SECURE_BOOT_EN)&&p&&p->encrypted;
}
void logVaultProtectionStatus(){
    auto p=esp_partition_find_first(ESP_PARTITION_TYPE_DATA,
        static_cast<esp_partition_subtype_t>(0x40),"vault");
    Serial.printf("SECURITY_STATUS secure_boot=%u flash_release=%u encrypted_vault=%u\n",
        esp_efuse_read_field_bit(ESP_EFUSE_SECURE_BOOT_EN),
        esp_get_flash_encryption_mode()==ESP_FLASH_ENC_MODE_RELEASE,p&&p->encrypted);
}
static bool allowed(){
#ifdef LAB_ALLOW_PLAINTEXT_VAULT
    return true;
#else
    return vaultProtected();
#endif
}
static const esp_partition_t* partition(){return esp_partition_find_first(ESP_PARTITION_TYPE_DATA,
    static_cast<esp_partition_subtype_t>(0x40),"vault");}
static bool decode(const String& raw,Config& c){
    DynamicJsonDocument d(settings::VaultMaxBytes*2);
    if(deserializeJson(d,raw)||d["schema"]!=1)return false;
    c.ssid=d["ssid"].as<String>(); c.wifiPassword=d["wifi_password"].as<String>();
    c.botToken=d["telegram_token"].as<String>(); c.chatId=d["chat_id"].as<int64_t>();
    c.userId=d["user_id"].as<int64_t>(); c.agentHost=d["agent_host"].as<String>();
    c.agentPort=d["agent_port"]|8443; c.agentKey=d["agent_key"].as<String>();
    c.agentCa=d["agent_ca"].as<String>(); c.telegramCa=d["telegram_ca"].as<String>();
    c.targetSid=d["target_sid"].as<String>(); c.credential=d["credential"].as<String>();
    String kind=d["credential_kind"]|"numeric_pin";
    if(kind!="numeric_pin"&&kind!="password_us")return false;
    c.pin=kind=="numeric_pin"; c.keyIntervalMs=d["key_interval_ms"]|100;
    return !c.ssid.isEmpty()&&!c.botToken.isEmpty()&&c.chatId>0&&c.userId>0&&
        !c.agentHost.isEmpty()&&c.agentHost.indexOf('/')<0&&c.agentKey.length()==64&&
        c.agentCa.startsWith("-----BEGIN CERTIFICATE-----")&&
        c.telegramCa.startsWith("-----BEGIN CERTIFICATE-----")&&c.targetSid.startsWith("S-1-")&&
        c.keyIntervalMs>=40&&c.keyIntervalMs<=500&&c.agentPort>0&&
        parseMac(d["mac"]|"",c.mac)&&validCredential(c.credential.c_str(),c.pin);
}
bool loadVault(Config& c){
    if(!allowed())return false;
    auto p=partition(); if(!p)return false;
    uint32_t length=0;
    if(esp_partition_read(p,0,&length,sizeof(length))!=ESP_OK||length==0||length>settings::VaultMaxBytes)return false;
    char* buf=new char[length+1];
    bool ok=esp_partition_read(p,32,buf,length)==ESP_OK;
    buf[length]=0;
    if(ok)ok=decode(String(buf),c);
    mbedtls_platform_zeroize(buf,length+1); delete[] buf;
    return ok;
}
bool loadAttemptLatch(){Preferences p;if(!p.begin("safety",false))return true;
    bool value=p.getBool("attempt",false);p.end();return value;}
bool setAttemptLatch(bool v){Preferences p;if(!p.begin("safety",false))return false;
    bool ok=p.putBool("attempt",v)==1;p.end();return ok;}
static void accept(const String& raw){
    if(raw=="RESET_ATTEMPT"){
        Serial.println(setAttemptLatch(false)?"ATTEMPT_RESET_OK":"ERROR_STORAGE");return;
    }
    if(!allowed()){Serial.println("ERROR_VAULT_REQUIRES_FLASH_ENCRYPTION_AND_SECURE_BOOT");return;}
    Config candidate;
    if(!decode(raw,candidate)){Serial.println("ERROR_CONFIG");return;}
    auto p=partition();if(!p){Serial.println("ERROR_PARTITION");return;}
    size_t padded=(raw.length()+31)&~size_t(31);
    auto buf=static_cast<uint8_t*>(calloc(1,padded+32));
    if(!buf){Serial.println("ERROR_MEMORY");return;}
    uint32_t length=raw.length(); memcpy(buf,&length,4);memcpy(buf+32,raw.c_str(),length);
    bool ok=esp_partition_erase_range(p,0,p->size)==ESP_OK&&
        esp_partition_write(p,0,buf,padded+32)==ESP_OK;
    mbedtls_platform_zeroize(buf,padded+32);free(buf);
    Serial.println(ok?"PROVISION_OK_REBOOT":"ERROR_STORAGE");
}
void provisionWindow(){
    Serial.println("UART provisioning: 30s; input is never echoed. Native USB is inactive.");
    String line;line.reserve(settings::VaultMaxBytes);
    uint32_t started=millis();bool overflow=false;
    while(!elapsed(millis(),started,settings::ProvisionWindowMs)){
        while(Serial.available()){
            char c=Serial.read();
            if(c=='\n'){
                if(!overflow&&!line.isEmpty())accept(line);
                if(line.length())mbedtls_platform_zeroize(const_cast<char*>(line.c_str()),line.length());
                line="";overflow=false;
            }else if(c!='\r'){
                if(line.length()<settings::VaultMaxBytes&&!overflow)line+=c;else overflow=true;
            }
        }
        delay(2);
    }
    if(line.length())mbedtls_platform_zeroize(const_cast<char*>(line.c_str()),line.length());
}
