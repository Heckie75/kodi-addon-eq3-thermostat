import os
import re
import sys
import subprocess

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib.util import MAX_THERMOSTATS


class ScannerError(Exception):
    pass


def exec_eqiva_scan(progress=None):
    macs = []
    eqiva_path = os.path.join(
        os.path.dirname(__file__), "eqiva.py")
    try:
        process = subprocess.Popen(
            [sys.executable, eqiva_path, "--scan"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE)
        while process.poll() is None:
            if progress and progress.iscanceled():
                process.terminate()
                process.communicate()
                raise ScannerError("Scan cancelled")
            xbmc.sleep(100)
        out, _ = process.communicate()
    except OSError as ex:
        raise ScannerError(str(ex))
    for match in re.finditer(
            r"([0-9A-Fa-f:]+)\s+(.+)",
            out.decode("utf-8")):
        mac = match.group(1)
        if re.match(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", mac):
            macs.append(mac.upper())
    return macs


def discover():
    addon = xbmcaddon.Addon()
    progress = xbmcgui.DialogProgress()
    progress.create(
        heading=addon.getLocalizedString(32001),
        message=addon.getLocalizedString(32003))
    try:
        progress.update(percent=10,
                        message=addon.getLocalizedString(32003))
        macs = exec_eqiva_scan(progress)
        progress.update(percent=90,
                        message=addon.getLocalizedString(32062))
        inserts = []
        free = []

        for mac in macs:
            known = False
            for i in range(MAX_THERMOSTATS):
                configured = addon.getSetting("dev_mac_%i" % i)
                enabled = addon.getSettingBool("dev_enabled_%i" % i)
                if configured == mac:
                    known = True
                elif (configured == "" or not enabled) and i not in free:
                    free.append(i)
            if not known:
                inserts.append(mac)

        progress.update(percent=100,
                        message=addon.getLocalizedString(32062))

        if inserts and not free:
            xbmcgui.Dialog().ok(
                heading=addon.getLocalizedString(32001),
                message=addon.getLocalizedString(32053))
            return

        for mac in inserts:
            slot = free.pop(0)
            addon.setSetting("dev_mac_%i" % slot, mac)
            if not addon.getSetting("dev_alias_%i" % slot):
                addon.setSetting("dev_alias_%i" % slot,
                                 addon.getLocalizedString(32054) % (slot + 1))
            addon.setSettingBool("dev_enabled_%i" % slot, True)
            addon.setSettingBool("dev_preselect_%i" % slot, False)
            addon.setSettingInt("dev_order_%i" % slot, slot + 1)
            addon.setSetting("dev_icon_%i" % slot, "addon")

        dialog = xbmcgui.Dialog()
        if not macs:
            dialog.notification(addon.getLocalizedString(32001),
                                addon.getLocalizedString(32055))
        elif not inserts:
            dialog.notification(addon.getLocalizedString(32001),
                                addon.getLocalizedString(32056))
        else:
            dialog.notification(addon.getLocalizedString(32001),
                                addon.getLocalizedString(32057) % len(inserts))
    except (ScannerError, OSError):
        xbmcgui.Dialog().ok(
            heading=addon.getLocalizedString(32001),
            message=addon.getLocalizedString(32055))
    finally:
        progress.close()
        xbmc.sleep(500)
        xbmc.executebuiltin("Addon.OpenSettings(script.eqiva)")
