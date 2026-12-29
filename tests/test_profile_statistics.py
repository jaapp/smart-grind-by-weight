"""Compile the production statistics manager with portable storage doubles."""
from pathlib import Path
import subprocess,tempfile,os
ROOT=Path(__file__).resolve().parents[1]

PREFERENCES = r'''

#pragma once
#include <map>
#include <string>
#include <vector>
#include <cstring>
#include <cstdint>
class Preferences {
public:
    inline static std::map<std::string,std::vector<unsigned char>> data;
    inline static int writes=0;
    bool begin(const char*,bool) { return true; }
    void end() {}
    void clear() { data.clear(); }
    size_t getBytesLength(const char* key) { return data[key].size(); }
    size_t getBytes(const char* key,void* out,size_t n) {
        n=std::min(n,data[key].size());if(n)memcpy(out,data[key].data(),n);return n;
    }
    size_t putBytes(const char* key,const void* bytes,size_t n) {
        ++writes;const auto* p=static_cast<const unsigned char*>(bytes);data[key]={p,p+n};return n;
    }
    uint32_t getUInt(const char*,uint32_t fallback) { return fallback; }
    float getFloat(const char*,float fallback) { return fallback; }
};
'''

TEST = r'''

#include "statistics_manager.h"
#include <cassert>
#include <cstdio>
uint32_t millis(){return 0;}
int main(){Preferences p;StatisticsSnapshot old;old.total_grinds=7;old.single_shots=3;old.double_shots=4;old.time_mode_grinds=7;p.putBytes("snapshot",&old,sizeof(old));
StatisticsManager s;s.init(&p);assert(s.get_single_shots()==3&&s.get_double_shots()==4);
s.update_grind_session(0,0,0,false,1000,1);s.update_grind_session(20,0,0,false,1000,0);s.update_grind_session(0,0,0,false,1000,2);s.update_grind_session(30,0,0,true,1000,0);s.update_grind_session(5,0,0,true,1000,2);
assert(s.get_total_grinds()==12&&s.get_single_shots()==5&&s.get_double_shots()==5&&s.get_custom_shots()==2);assert(s.get_time_mode_grinds()==10&&s.get_weight_mode_grinds()==2);
StatisticsManager reboot;reboot.init(&p);assert(reboot.get_double_shots()==5&&reboot.get_single_shots()==5&&reboot.get_custom_shots()==2);puts("PASS: selected profiles in both modes,zero weight,small custom doses,reboot persistence and unchanged historical counters");}
'''

with tempfile.TemporaryDirectory() as name:
    tmp=Path(name);(tmp/'freertos').mkdir()
    (tmp/'Preferences.h').write_text(PREFERENCES)
    (tmp/'Arduino.h').write_text('#pragma once\n#include <cstdint>\nuint32_t millis();\n')
    (tmp/'freertos/FreeRTOS.h').write_text('#pragma once\n#define portMAX_DELAY 0\n')
    (tmp/'freertos/semphr.h').write_text('''#pragma once
struct StaticSemaphore_t {};
using SemaphoreHandle_t=void*;
inline void* xSemaphoreCreateMutexStatic(StaticSemaphore_t* m) { return m; }
inline void xSemaphoreTake(void*,int) {}
inline void xSemaphoreGive(void*) {}
''')
    cpp=tmp/'stats.cpp';cpp.write_text(TEST);exe=tmp/'stats'
    subprocess.run(['clang++','-std=c++17','-fsanitize='+os.environ.get('DISPLAY_TEST_SANITIZERS', 'undefined'),'-I'+str(tmp),
        '-I'+str(ROOT/'src/system'),str(ROOT/'src/system/statistics_manager.cpp'),str(cpp),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
