/* Spike: Pico-Controller (OpenXR-Actions) -> virtuelles SDL-Gamepad.
 * Die Runtime liest Gamepads ueber SDL; ein virtuelles Gamepad vom Typ GAMEPAD
 * wird wie ein echtes behandelt. Aufruf einmal pro Frame im Present-Pfad. */
#include <SDL3/SDL.h>
#include <jni.h>
#include <string.h>
#include <stdio.h>
#include "mod_plugins.h"
#include "psx_openxr.h"

extern int psx_android_menu_is_open(void);
extern void psx_android_menu_open(void);
extern int savestate_request_save(int slot);
extern int savestate_request_load(int slot);

/* "Start again" in the menu: Android starts the app anew (GameActivity.restart), this process then ends. */
void psx_android_relaunch(void) {
    JNIEnv *env = (JNIEnv *)SDL_GetAndroidJNIEnv();
    jobject activity = (jobject)SDL_GetAndroidActivity();
    if (!env || !activity) return;
    jclass c = (*env)->GetObjectClass(env, activity);
    jmethodID restart = (*env)->GetMethodID(env, c, "restart", "()V");
    if (restart) (*env)->CallVoidMethod(env, activity, restart);
    if ((*env)->ExceptionCheck(env)) (*env)->ExceptionClear(env);
    (*env)->DeleteLocalRef(env, c);
    (*env)->DeleteLocalRef(env, activity);
}

static SDL_Joystick *s_joy;
static int s_tried;

static void set_btn(int idx, int down) { SDL_SetJoystickVirtualButton(s_joy, idx, down ? true : false); }
static int16_t axis16(float v) { if (v > 1) v = 1; if (v < -1) v = -1; return (int16_t)(v * 32767.0f); }

void psx_android_xr_pump_input(void) {
    if (!s_joy) {
        if (s_tried) return;
        s_tried = 1;
        SDL_VirtualJoystickDesc d; SDL_INIT_INTERFACE(&d);
        d.type = SDL_JOYSTICK_TYPE_GAMEPAD;
        d.naxes = SDL_GAMEPAD_AXIS_COUNT;
        d.nbuttons = SDL_GAMEPAD_BUTTON_COUNT;
        d.name = "Pico controllers";
        d.vendor_id = 0x2D40; d.product_id = 0x0004;
        SDL_JoystickID id = SDL_AttachVirtualJoystick(&d);
        if (!id) { fprintf(stdout, "psxrecomp: virtual gamepad attach failed: %s\n", SDL_GetError()); return; }
        s_joy = SDL_OpenJoystick(id);
        if (!SDL_IsGamepad(id)) {
            char guid[64]; SDL_GUIDToString(SDL_GetJoystickGUIDForID(id), guid, sizeof guid);
            char map[512];
            snprintf(map, sizeof map, "%s,Pico controllers,a:b0,b:b1,x:b2,y:b3,back:b4,guide:b5,start:b6,"
                     "leftstick:b7,rightstick:b8,leftshoulder:b9,rightshoulder:b10,dpup:b11,dpdown:b12,"
                     "dpleft:b13,dpright:b14,leftx:a0,lefty:a1,rightx:a2,righty:a3,lefttrigger:a4,righttrigger:a5,",
                     guid);
            int r = SDL_AddGamepadMapping(map);
            fprintf(stdout, "psxrecomp: virtual gamepad not recognised; added mapping (%d), now gamepad=%d guid=%s\n",
                    r, SDL_IsGamepad(id) ? 1 : 0, guid);
        } else {
            char guid[64]; SDL_GUIDToString(SDL_GetJoystickGUIDForID(id), guid, sizeof guid);
            fprintf(stdout, "psxrecomp: virtual gamepad is a recognised gamepad, guid=%s\n", guid);
        }
        fprintf(stdout, "psxrecomp: virtual gamepad for Pico controllers attached (id %u, %s)\n",
                (unsigned)id, s_joy ? "open" : "NOT open");
        return;
    }
    PSXModOpenXRInput in; memset(&in, 0, sizeof in); in.struct_size = sizeof in;
    if (!psx_openxr_input(&in)) return;
    static unsigned n;
    if ((n++ % 300u) == 0)
        fprintf(stdout, "psxrecomp: xr input focused=%u active=%u/%u L(%.2f,%.2f) R(%.2f,%.2f) trig=%.2f/%.2f btn=%x/%x\n",
                in.focused, in.active[0], in.active[1], in.stick[0][0], in.stick[0][1], in.stick[1][0], in.stick[1][1],
                in.trigger[0], in.trigger[1], in.buttons[0], in.buttons[1]);
    /* Beide Griffe 1,5 s gedrueckt halten: Leinwand neu auf den Kopf zentrieren. */
    { static int hold; if (in.squeeze[0] > 0.8f && in.squeeze[1] > 0.8f) { if (++hold == 75) { psx_openxr_recenter(); fprintf(stdout, "psxrecomp: screen recentred\n"); } } else hold = 0; }
    /* Rechter Stick-Klick: Schnellspeichern (Slot 1). Beide Griffe + Klick: Slot 1 laden. */
    { static int prev; const int now = (in.buttons[1] & 8u) != 0;
      if (now && !prev) {
          const int both = in.squeeze[0] > 0.8f && in.squeeze[1] > 0.8f;
          const int ok = both ? savestate_request_load(1) : savestate_request_save(1);
          fprintf(stdout, "psxrecomp: quick%s slot 1 -> %d\n", both ? "load" : "save", ok);
      }
      prev = now; }
    /* The menu: hold the left menu button, or press it with both grips. A short press is the game's Start. */
    static int held, start;
    const int menu = (in.buttons[0] & 4u) != 0, with = in.squeeze[0] > 0.8f && in.squeeze[1] > 0.8f;
    if (menu) {
        if (held >= 0 && (++held >= 30 || with)) { held = -1; psx_android_menu_open(); }
    } else {
        if (held > 0) start = 6;
        held = 0;
    }
    const float dz = 0.5f;
    int menu_dir = 0;
    /* Linker Stick: Steuerkreuz und linke Achsen. y: OpenXR oben = +, SDL unten = +. */
    float lx = in.stick[0][0], ly = -in.stick[0][1];
    /* The menu listens to the stick and to the cross, so one push would count twice. There it gets the cross
     * alone, one direction at a time, and the next one only after the stick has come back. */
    { static int dir;                       /* 1 up, 2 down, 3 left, 4 right */
      if (psx_android_menu_is_open()) {
          const float ax = lx < 0 ? -lx : lx, ay = ly < 0 ? -ly : ly, far = ax > ay ? ax : ay;
          if (far < 0.35f) dir = 0;
          else if (!dir && far > 0.65f) dir = ay >= ax ? (ly < 0 ? 1 : 2) : (lx < 0 ? 3 : 4);
          lx = ly = 0;
      } else dir = 0;
      menu_dir = dir; }
    SDL_SetJoystickVirtualAxis(s_joy, SDL_GAMEPAD_AXIS_LEFTX, axis16(lx));
    SDL_SetJoystickVirtualAxis(s_joy, SDL_GAMEPAD_AXIS_LEFTY, axis16(ly));
    SDL_SetJoystickVirtualAxis(s_joy, SDL_GAMEPAD_AXIS_RIGHTX, axis16(in.stick[1][0]));
    SDL_SetJoystickVirtualAxis(s_joy, SDL_GAMEPAD_AXIS_RIGHTY, axis16(-in.stick[1][1]));
    SDL_SetJoystickVirtualAxis(s_joy, SDL_GAMEPAD_AXIS_LEFT_TRIGGER, axis16(in.trigger[0]));
    SDL_SetJoystickVirtualAxis(s_joy, SDL_GAMEPAD_AXIS_RIGHT_TRIGGER, axis16(in.trigger[1]));
    set_btn(SDL_GAMEPAD_BUTTON_DPAD_UP, ly < -dz || menu_dir == 1);
    set_btn(SDL_GAMEPAD_BUTTON_DPAD_DOWN, ly > dz || menu_dir == 2);
    set_btn(SDL_GAMEPAD_BUTTON_DPAD_LEFT, lx < -dz || menu_dir == 3);
    set_btn(SDL_GAMEPAD_BUTTON_DPAD_RIGHT, lx > dz || menu_dir == 4);
    /* Rechts: A=Kreuz, B=Kreis. Links: X=Quadrat, Y=Dreieck. */
    set_btn(SDL_GAMEPAD_BUTTON_SOUTH, in.buttons[1] & 1u);
    set_btn(SDL_GAMEPAD_BUTTON_EAST, in.buttons[1] & 2u);
    set_btn(SDL_GAMEPAD_BUTTON_WEST, in.buttons[0] & 1u);
    set_btn(SDL_GAMEPAD_BUTTON_NORTH, in.buttons[0] & 2u);
    set_btn(SDL_GAMEPAD_BUTTON_START, start > 0);
    if (start > 0) start--;
    set_btn(SDL_GAMEPAD_BUTTON_BACK, in.buttons[0] & 8u);         /* linker Stick-Klick = Select */
    set_btn(SDL_GAMEPAD_BUTTON_LEFT_SHOULDER, in.squeeze[0] > 0.5f);
    set_btn(SDL_GAMEPAD_BUTTON_RIGHT_SHOULDER, in.squeeze[1] > 0.5f);
    /* Zusaetzlich: Triggerfinger als Bestaetigen/Gas, falls A nicht erreichbar ist. */
    if (in.trigger[1] > 0.6f) set_btn(SDL_GAMEPAD_BUTTON_SOUTH, 1);
}
