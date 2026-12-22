#!/usr/bin/env python3
"""XTest input in guest (binario B): click/type/key via Xlib. DISPLAY env."""
import sys, time
from Xlib import X, display
from Xlib.ext import xtest
from Xlib import XK
d = display.Display()
cmd = sys.argv[1]
if cmd == "click":
    x, y = int(sys.argv[2]), int(sys.argv[3])
    xtest.fake_input(d, X.MotionNotify, x=x, y=y); d.sync(); time.sleep(0.5)
    xtest.fake_input(d, X.ButtonPress, 1); d.sync(); time.sleep(0.3)
    xtest.fake_input(d, X.ButtonRelease, 1); d.sync()
    print("click", x, y)
elif cmd == "type":
    # Layout Xorg default us in binario B (Xorg manuale): mappa diretta.
    for ch in sys.argv[2]:
        ks = XK.string_to_keysym(ch)
        special = {" ": XK.XK_space, "-": XK.XK_minus, "_": XK.XK_underscore,
                   ".": XK.XK_period, "/": XK.XK_slash}
        if ch in special: ks = special[ch]
        kc = d.keysym_to_keycode(ks)
        shift = ch.isupper() or ch in "!@#$%^&*()_+{}|:\"<>?~"
        skc = d.keysym_to_keycode(XK.XK_Shift_L)
        if shift: xtest.fake_input(d, X.KeyPress, skc)
        xtest.fake_input(d, X.KeyPress, kc); d.sync(); time.sleep(0.08)
        xtest.fake_input(d, X.KeyRelease, kc)
        if shift: xtest.fake_input(d, X.KeyRelease, skc)
        d.sync(); time.sleep(0.08)
    print("typed", len(sys.argv[2]))
elif cmd == "key":
    names = {"ret": "Return", "tab": "Tab", "spc": "space", "esc": "Escape",
             "ctrl-a": None, "shift-tab": None}
    for k in sys.argv[2:]:
        if k == "ctrl-a":
            ck = d.keysym_to_keycode(XK.XK_Control_L); ak = d.keysym_to_keycode(XK.XK_a)
            xtest.fake_input(d, X.KeyPress, ck); xtest.fake_input(d, X.KeyPress, ak); d.sync(); time.sleep(0.15)
            xtest.fake_input(d, X.KeyRelease, ak); xtest.fake_input(d, X.KeyRelease, ck); d.sync()
        elif k == "shift-tab":
            sk = d.keysym_to_keycode(XK.XK_Shift_L); tk = d.keysym_to_keycode(XK.XK_Tab)
            xtest.fake_input(d, X.KeyPress, sk); xtest.fake_input(d, X.KeyPress, tk); d.sync(); time.sleep(0.15)
            xtest.fake_input(d, X.KeyRelease, tk); xtest.fake_input(d, X.KeyRelease, sk); d.sync()
        else:
            ks = XK.string_to_keysym(names.get(k, k)); kc = d.keysym_to_keycode(ks)
            xtest.fake_input(d, X.KeyPress, kc); d.sync(); time.sleep(0.15)
            xtest.fake_input(d, X.KeyRelease, kc); d.sync()
        time.sleep(0.3)
    print("keys done")
