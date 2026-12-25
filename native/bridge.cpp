// SPDX-License-Identifier: GPL-3.0-or-later
#include <cstdint>
#include <cmath>
#include <chrono>
#include <thread>
#include <iostream>
#include <poll.h>
#include <unistd.h>
#include <uvc_camera.h>

using namespace uvc;
using std::string;

// Prefix protocol records to keep vendor diagnostics out of the UI.
template<class... T> void emit(const string& name, T... values) {
    std::cout << "\n@" << name;
    ((std::cout << ' ' << values), ...);
    std::cout << std::endl;
}

// Keep the same SDK controller for start and stop. A missing heartbeat
// (including a hung or closed GUI) releases both axes independently of Qt.
static bool drive(UVCCameraExtendController& camera, int dx, int dy, int speed) {
    using Direction = CameraControlRelativeValue;
    using namespace std::chrono_literals;
    if (speed < 1 || speed > 10) return false;
    auto axis = [speed](int sign) -> CameraControlRelativeInfo {
        return {speed, sign > 0 ? Direction::ClockwiseMove :
                   sign < 0 ? Direction::AntiClockwiseMove : Direction::Stop};
    };
    if (std::abs(dx) + std::abs(dy) != 1) return false;
    // Relative tilt is positive down, opposite to absolute pitch.
    bool started = camera.SetPanTiltRelative(axis(dx),axis(-dy));
    if (started) {
        // Give a quick tap enough time to register on the motor.
        std::this_thread::sleep_for(55ms);
        pollfd input{STDIN_FILENO,POLLIN,0};
        char signal{};
        while (poll(&input,1,350)>0 && read(input.fd,&signal,1)==1 && signal=='+') {}
    }
    for (int attempt=0; attempt<3; ++attempt) {
        if (camera.SetPanTiltRelative(axis(0),axis(0))) return started;
        std::this_thread::sleep_for(20ms);
    }
    return false;
}

int main(int argc, char** argv) try {
    if (argc==2 && string(argv[1])=="--check") return 0;
    std::vector<UVCCameraInfo> devices;
    GetUVCCameraList(devices);
    for (auto &d : devices) {
        if (d.vendor_id != 0x2e1a) continue;
        const auto pid = d.product_id;
        const bool original = pid==kLinkId_;
        const bool fixed = pid==kPUC2ProductHostId_ || pid==kPUC3ProductHostId_;
        const bool pro = pid==kPUC3ProductFlowId_ || pid==kPUC3ProductHostId_;
        if (!original && !fixed && !pro && pid!=kPUC2ProductFlowId_) continue;
        if (argc == 1) {
            emit("device", d.display_name);
            continue;
        }
        if (argv[1] != d.display_name) continue;
        UVCCameraController c(d);
        UVCCameraExtendController x(d);
        string key = argc > 2 ? argv[2] : "";
        int v = argc > 3 ? std::stoi(argv[3]) : 0;
        if (!key.empty() && key != "position" && argc < 4) return 2;
        if (key.empty()) emit("product",pid);
        if (fixed && (key=="drive" || key=="pt" || key=="wake" || key=="privacy")) return 2;
        // Only the tested Pro needs pitch first. Other gimbals follow the SDK header.
        const bool pitchFirst = pid==kPUC3ProductFlowId_;
        auto readPose = [&](int32_t& yaw, int32_t& pitch) {
            return !fixed && (pitchFirst ? x.GetPanTiltAbsoluteValue(pitch,yaw)
                                        : x.GetPanTiltAbsoluteValue(yaw,pitch));
        };
        auto setPose = [&](int32_t yaw, int32_t pitch) {
            return !fixed && (pitchFirst ? x.SetPanTiltAbsolute(pitch,yaw)
                                        : x.SetPanTiltAbsolute(yaw,pitch));
        };
        if (key == "drive" && (argc == 5 || argc == 6))
            return !drive(x,v,std::stoi(argv[4]),argc == 6 ? std::stoi(argv[5]) : 2);
        if (key == "pt" && argc == 5)
            return !setPose(v,std::stoi(argv[4]));
        int32_t pan{}, tilt{};
        if ((key.empty() || key == "position") && readPose(pan,tilt)) emit("pt",pan,tilt);
        bool privacy{};
        int kind{};
        if (key == "wake") {
            // Allow the gimbal to settle before checking its parked position.
            using namespace std::chrono_literals;
            VideoMode mode{};
            VideoModeAuxiliaryData aux{};
            if (x.GetVideoMode(mode,aux) && mode != VideoMode::Normal) {
                if (!x.SetVideoMode(VideoMode::Normal,{})) return 1;
                std::this_thread::sleep_for(1200ms);
            }
            for (int attempt=0; attempt<2; ++attempt) {
                bool parked = readPose(pan,tilt) && tilt <= -80*3600;
                if (x.GetPrivacyMode(kind,privacy) && !privacy && !parked) return 0;
                x.SetPrivacyMode(false);
                std::this_thread::sleep_for(250ms);
                if (parked && readPose(pan,tilt) && tilt <= -80*3600)
                    setPose(pan,0);
                std::this_thread::sleep_for(800ms);
            }
            return !x.GetPrivacyMode(kind,privacy) || privacy;
        }
        if (key == "privacy") return !x.SetPrivacyMode(v);
        if (!fixed && (key.empty() || key == "position") && x.GetPrivacyMode(kind,privacy))
            emit("privacy",privacy,kind);
        auto readZoom = [&](long& zoom) {
            uint16_t actual{};
            if (x.GetRealZoomValue(actual) && actual >= 100 && actual <= 400) {
                zoom = actual;
                return true;
            }
            return c.GetZoomAbsolute(zoom);
        };
        if (key == "position") {
            long zoom{};
            VideoMode mode{};
            VideoModeAuxiliaryData data{};
            if (readZoom(zoom)) emit("zoom", zoom);
            if (x.GetVideoMode(mode,data)) emit("mode", int(mode));
            return 0;
        }
        CameraControlInfo a{}, b{};
        if (!fixed && key.empty() && c.GetPanTiltAbsoluteRange(a,b)) emit("bounds",a.min,a.max,b.min,b.max);

#define RANGE(id, prop, suffix, type) { \
    if (key == id) return !c.Set##prop##suffix(v); \
    type cur{}; CameraControlInfo info{}; \
    if (key.empty() && c.Get##prop##Range(info) && c.Get##prop##suffix(cur)) \
        emit(id, cur, info.min, info.max, info.step, info.def); }
        if (key == "zoom") return !c.SetZoomAbsolute(v);
        long zoom{};
        if (key.empty() && c.GetZoomAbsoluteRange(a) && readZoom(zoom))
            emit("zoom",zoom,a.min,a.max,a.step,a.def);
        RANGE("focus",FocusAbsolute,,long)
        RANGE("brightness",Brightness,Value,int16_t)
        RANGE("contrast",Contrast,Value,uint16_t)
        RANGE("sharpness",Sharpness,Value,uint16_t)
        RANGE("saturation",Saturation,Value,uint16_t)
        RANGE("temperature",WhitebalanceTemperature,Value,uint16_t)
#define CONTROL(id, obj, type, get, set) { \
    if (key == id) return !obj.set(static_cast<type>(v)); \
    type value{}; if (key.empty() && obj.get(value)) emit(id, static_cast<int>(value)); }
        CONTROL("af",c,bool,GetAutoFocusStatus,EnableAutoFocus)
        CONTROL("ae",x,bool,GetAutoExposureStatus,EnableAutoExposure)
        CONTROL("awb",c,uint8_t,GetWhitebalanceTemperatureMode,SetWhitebalanceTemperatureMode)
        CONTROL("frequency",c,PowerLineFrequency,GetPowerLineFrequency,SetPowerLineFrequency)
        CONTROL("shutter",c,long,GetShutterSpeed,SetShutterSpeed)
        CONTROL("iso",x,uint16_t,GetISOValue,SetISOValue)
        CONTROL("speed",x,TrackSpeed,GetTrackSpeed,SetTrackSpeed)
        CONTROL("composition",x,CompositionStyle,GetCompositionStyle,SetCompositionStyle)
        if (!fixed && !original) {
            CONTROL("group",x,int,GetDefaultTrackMode,SetDefaultTrackMode)
        }
        CONTROL("noise",x,bool,GetAudioNoiseStatus,EnableAudioNoiseReduction)
        CONTROL("level",x,bool,GetEnableHorizontalCorrection,EnableHorizontalCorrection)
        if (key=="audio") {
            if (original || v<0 || v>(pro ? 3 : 2)) return 2;
            return pro ? !x.SetAudioDirectionMode(AudioDirectionMode(v))
                       : !x.SetAudioCaptureMode(AudioCaptureMode(v));
        }
        if (key.empty() && !original) {
            int audio = pro ? int(x.GetAudioDirectionMode()) : int(x.GetAudioCaptureMode());
            if (audio>=0 && audio<=(pro ? 3 : 2)) emit("audio",audio);
        }
        float ev{};
        if (key == "ev") return !x.SetExposureCompensation(v/10.f);
        if (key.empty() && x.GetExposureCompensation(ev)) emit("ev",std::lround(ev*10),-30,30,3,0);
        VideoMode mode{};
        VideoModeAuxiliaryData aux{};
        if (key == "mode") {
            using namespace std::chrono_literals;
            auto waitForMode = [&](VideoMode target) {
                // The device can acknowledge a write while reporting 0xff or a stale mode.
                for (int i=0; i<30; ++i) {
                    std::this_thread::sleep_for(100ms);
                    if (x.GetVideoMode(mode,aux) && mode==target) return true;
                }
                return false;
            };
            if (fixed && (argc!=4 || VideoMode(v)==VideoMode::AutoComposition)) return 2;
            if (original && VideoMode(v)==VideoMode::AutoFraming) return 2;
            if (VideoMode(v)==VideoMode::DeskView) {
                // Fixed lenses require a manual mount adjustment, no motor snapshot.
                if (fixed) return !x.SetVideoMode(VideoMode::DeskView,{}) ||
                                  !waitForMode(VideoMode::DeskView);
                if (!x.GetVideoMode(mode,aux)) return 1;
                if (mode==VideoMode::DeskView) return 0;
                // Let any pending zoom or directional motion settle before sampling.
                std::this_thread::sleep_for(250ms);
                if (!readPose(pan,tilt) || !readZoom(zoom)) return 5;
                if (!x.SetVideoMode(VideoMode::DeskView,{})) return 1;
                if (!waitForMode(VideoMode::DeskView)) return 1;
                emit("before",pan,tilt,zoom);
                return 0;
            }
            if (VideoMode(v)==VideoMode::Normal && argc==7) {
                const int targetPan=std::stoi(argv[4]), targetTilt=std::stoi(argv[5]);
                const int targetZoom=std::stoi(argv[6]);
                if (!x.SetVideoMode(VideoMode::Normal,{})) return 1;
                // Mode acknowledgement can precede the firmware's own return move.
                std::this_thread::sleep_for(500ms);
                bool sent=false;
                for (int i=0; i<30; ++i) {
                    std::this_thread::sleep_for(100ms);
                    if (!x.GetVideoMode(mode,aux) || mode!=VideoMode::Normal) continue;
                    if (!x.GetPrivacyMode(kind,privacy) || privacy) return 6;
                    if (sent && readPose(pan,tilt) && readZoom(zoom)
                            && std::abs(pan-targetPan)<=720 && std::abs(tilt-targetTilt)<=720
                            && std::abs(zoom-targetZoom)<=1) return 0;
                    if (!sent || i==12) {
                        if (!setPose(targetPan,targetTilt) ||
                            !c.SetZoomAbsolute(targetZoom)) return 6;
                        sent=true;
                    }
                }
                return 6;
            }
            const auto target = VideoMode(v);
            const bool tracking = target==VideoMode::AutoComposition || target==VideoMode::AutoFraming;
            if (tracking || target==VideoMode::Normal) {
                // An idle Link can park without setting its privacy flag. Sending
                // tracking then can leave the device reporting 0xff until wake.
                if (tracking && readPose(pan,tilt) && tilt <= -80*3600 &&
                    x.GetVideoMode(mode,aux) && mode==VideoMode::Normal) return 7;
                if (!x.SetVideoMode(target,{})) return 1;
                if (waitForMode(target)) return 0;
                return tracking ? 8 : 9;
            }
            if (target==VideoMode::Whiteboard) return !x.SetVideoMode(target,aux);
            return 2;
        }
        if (key.empty() && x.GetVideoMode(mode,aux)) emit("mode",int(mode));
        if (key == "gestures") return !x.EnableAllGesture(v);
        std::map<Gesture,bool> gs;
        if (x.GetGestureStatus(gs))
            for (auto [g,on]:gs) {
                string id = "g"+std::to_string(int(g));
                if (key == id) return !x.EnableGestureWork(g,v);
                emit(id,on);
            }
        std::map<ExtendFuction,bool> fs;
        if (x.GetExtendFuncStatus(fs))
            for (auto [f,on]:fs) {
                string id = "f"+std::to_string(int(f));
                if (key == id) return !x.EnableExtendFuncWork(f,v);
                emit(id,on);
            }
        if (!key.empty()) return 2;
        std::vector<long> speeds;
        if (c.GetShutterSpeedList(speeds)) for (long s:speeds) emit("choice",s);
        std::vector<UVCMediaFormat> formats;
        if (c.GetMediaFormatList(formats))
            for (auto f:formats) emit("format",f.width,f.height,f.framerate);
        DeviceInfo info{};
        if (x.GetDeviceInfo(info)) emit("firmware", info.hostFirmwareVer);
        emit("ready",1);
        return 0;
    }
    return argc == 1 ? 0 : 3;
} catch (...) { return 4; }
