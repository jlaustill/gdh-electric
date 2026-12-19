# PlatformIO upload steps for the ROM DFU bootloader (a post: script, so it runs after the
# platform has set up its own dfu-util upload command).
#
# Before the upload: put a running board into the ROM DFU bootloader.
#
# If the application's USB serial port is present, open it at 1200 baud and close it (the
# "1200-baud touch"). The firmware then resets into the ROM bootloader. Wait until the DFU
# device appears, then let PlatformIO's normal dfu-util upload run. If no application port
# is present, the board is assumed to be in DFU already (BOOT0 held, or blank flash).

import subprocess
import time
from os.path import join

import serial
from serial.tools import list_ports

Import("env")  # noqa: F821  (provided by PlatformIO's SCons environment)

APPLICATION_USB_ID = (0x0483, 0x5740)  # STM32duino USB CDC
DFU_USB_ID = "0483:df11"  # STM32 ROM bootloader
DFU_WAIT_SECONDS = 10.0
APPLICATION_WAIT_SECONDS = 15.0
DFU_SETTLE_SECONDS = 1.5  # A leave takes about 0.45 s to disconnect and re-enumerate.
EXTRA_LEAVE_LIMIT = 2


def find_application_port():
    for port in list_ports.comports():
        if (port.vid, port.pid) == APPLICATION_USB_ID:
            return port.device
    return None


def dfu_device_present(dfu_util):
    listing = subprocess.run([dfu_util, "-l", "-d", DFU_USB_ID], capture_output=True, text=True)
    return f"[{DFU_USB_ID}]" in listing.stdout


def enter_dfu(source, target, env):  # noqa: ARG001  (SCons action signature)
    dfu_util = join(env.PioPlatform().get_package_dir("tool-dfuutil") or "", "bin", "dfu-util")

    application_port = find_application_port()
    if application_port is None:
        print("No application USB port found; assuming the board is already in DFU")
    else:
        print(f"1200-baud touch on {application_port}")
        touch = serial.Serial()
        touch.port = application_port
        touch.baudrate = 1200
        touch.open()
        try:
            touch.dtr = False
            touch.close()
        except (serial.SerialException, OSError):
            pass  # The board already reset and left the bus; that is the point.

    deadline = time.monotonic() + DFU_WAIT_SECONDS
    while not dfu_device_present(dfu_util):
        if time.monotonic() > deadline:
            env.Exit(f"No DFU device ({DFU_USB_ID}) after {DFU_WAIT_SECONDS:.0f} s")
        time.sleep(0.25)
    print("DFU device present")


def wait_for_application(source, target, env):  # noqa: ARG001  (SCons action signature)
    # dfu-util's exit status cannot show whether the new firmware runs. The upload passes
    # only when the application's USB serial port is back.
    #
    # ROM bootloader V9.2 on the H723, when entered by the application's jump (not by BOOT0
    # at reset), answers the first leave request by restarting its own DFU instead of
    # jumping to the application; the second leave works. Seen on every software entry on
    # the bench (2026-12-19), with no download involved. So if the DFU device comes back,
    # send it a bare leave request, at most EXTRA_LEAVE_LIMIT times.
    dfu_util = join(env.PioPlatform().get_package_dir("tool-dfuutil") or "", "bin", "dfu-util")
    extra_leaves = 0
    deadline = time.monotonic() + APPLICATION_WAIT_SECONDS
    time.sleep(DFU_SETTLE_SECONDS)
    while find_application_port() is None:
        if time.monotonic() > deadline:
            env.Exit(f"The application's USB port did not return within "
                     f"{APPLICATION_WAIT_SECONDS:.0f} s after the upload")
        if extra_leaves < EXTRA_LEAVE_LIMIT and dfu_device_present(dfu_util):
            extra_leaves += 1
            print(f"DFU device still present; extra leave request {extra_leaves}")
            subprocess.run([dfu_util, "-a", "0", "-d", DFU_USB_ID, "-s", "0x08000000:leave"],
                           capture_output=True, text=True)
            time.sleep(DFU_SETTLE_SECONDS)
            continue
        time.sleep(0.25)
    print(f"Application running: {find_application_port()} "
          f"(extra leave requests: {extra_leaves})")


env.AddPreAction("upload", enter_dfu)
env.AddPostAction("upload", wait_for_application)

# The upload itself: the platform's dfu-util command, run through dfu_upload.py so that the
# expected status error after `:leave` does not fail a good upload.
env.Replace(
    UPLOADCMD='"$PYTHONEXE" "%s" $UPLOADER $UPLOADERFLAGS "${SOURCE.get_abspath()}"'
    % join(env.subst("$PROJECT_DIR"), "scripts", "dfu_upload.py")
)
