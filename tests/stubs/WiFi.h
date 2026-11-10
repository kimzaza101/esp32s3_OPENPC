#pragma once
constexpr int WL_CONNECTED=3;
struct FakeWifi {int status()const{return WL_CONNECTED;}};
extern FakeWifi WiFi;
